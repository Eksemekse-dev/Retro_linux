/*
 * retrorun - a minimal libretro host for Retro Linux 2.0.
 *
 * Video goes straight to the Linux framebuffer, input comes from evdev and
 * audio from ALSA (loaded at run time, so no ALSA headers are needed).
 * SPDX-License-Identifier: MIT
 */
#define _GNU_SOURCE
#include <dirent.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <getopt.h>
#include <libgen.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <signal.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#include "libretro.h"

#define MAX_INPUTS 16
#define PATH_LEN 1024

/* ---- core --------------------------------------------------------------- */
static struct {
	void *handle;
	void (*init)(void);
	void (*deinit)(void);
	void (*get_system_info)(struct retro_system_info *);
	void (*get_system_av_info)(struct retro_system_av_info *);
	void (*set_environment)(retro_environment_t);
	void (*set_video_refresh)(retro_video_refresh_t);
	void (*set_audio_sample)(retro_audio_sample_t);
	void (*set_audio_sample_batch)(retro_audio_sample_batch_t);
	void (*set_input_poll)(retro_input_poll_t);
	void (*set_input_state)(retro_input_state_t);
	void (*run)(void);
	void (*reset)(void);
	size_t (*serialize_size)(void);
	bool (*serialize)(void *, size_t);
	bool (*unserialize)(const void *, size_t);
	bool (*load_game)(const struct retro_game_info *);
	void (*unload_game)(void);
	void *(*get_memory_data)(unsigned);
	size_t (*get_memory_size)(unsigned);
} core;

static const char *system_dir = ".", *save_dir = ".", *state_dir = ".";
static const char *volume_file, *controls_file;
static enum retro_pixel_format pixel_format = RETRO_PIXEL_FORMAT_0RGB1555;
static struct retro_system_av_info av;
static volatile sig_atomic_t quit_requested;
static unsigned long frames_drawn;
static int volume = 70;
static bool shutdown_requested;

static void die(const char *format, ...)
{
	va_list args;
	va_start(args, format);
	fputs("retrorun: ", stderr);
	vfprintf(stderr, format, args);
	fputc('\n', stderr);
	va_end(args);
	exit(1);
}

/* ---- video -------------------------------------------------------------- */
static struct {
	int fd;
	uint8_t *map;
	size_t size;
	unsigned width, height, bpp, stride;
	unsigned src_w, src_h, dst_w, dst_h, left, top;
	unsigned *xmap;
} fb = { .fd = -1 };

static void video_open(const char *device)
{
	struct fb_var_screeninfo var;
	struct fb_fix_screeninfo fix;

	fb.fd = open(device, O_RDWR | O_CREAT | O_CLOEXEC, 0644);
	if (fb.fd < 0)
		die("cannot open %s: %s", device, strerror(errno));
	if (ioctl(fb.fd, FBIOGET_VSCREENINFO, &var) == 0 &&
	    ioctl(fb.fd, FBIOGET_FSCREENINFO, &fix) == 0) {
		var.xoffset = var.yoffset = 0;
		ioctl(fb.fd, FBIOPAN_DISPLAY, &var);
		fb.width = var.xres;
		fb.height = var.yres;
		fb.bpp = var.bits_per_pixel;
		fb.stride = fix.line_length;
	} else {		/* regular file, used by the tests */
		fb.width = 640;
		fb.height = 480;
		fb.bpp = 32;
		fb.stride = fb.width * 4;
		if (ftruncate(fb.fd, (off_t)fb.stride * fb.height))
			die("cannot size %s", device);
	}
	if (fb.bpp != 16 && fb.bpp != 32)
		die("unsupported framebuffer depth %u", fb.bpp);
	fb.size = (size_t)fb.stride * fb.height;
	fb.map = mmap(NULL, fb.size, PROT_READ | PROT_WRITE, MAP_SHARED, fb.fd, 0);
	if (fb.map == MAP_FAILED)
		die("cannot map framebuffer");
	memset(fb.map, 0, fb.size);
}

/* Largest rectangle with the core's aspect ratio that fits the panel. */
static void video_layout(unsigned w, unsigned h)
{
	double aspect = av.geometry.aspect_ratio > 0 ? av.geometry.aspect_ratio : (double)w / h;

	fb.src_w = w;
	fb.src_h = h;
	fb.dst_h = fb.height;
	fb.dst_w = (unsigned)(fb.height * aspect + 0.5);
	if (fb.dst_w > fb.width) {
		fb.dst_w = fb.width;
		fb.dst_h = (unsigned)(fb.width / aspect + 0.5);
		if (fb.dst_h > fb.height)
			fb.dst_h = fb.height;
	}
	fb.left = (fb.width - fb.dst_w) / 2;
	fb.top = (fb.height - fb.dst_h) / 2;
	free(fb.xmap);
	fb.xmap = malloc(fb.dst_w * sizeof(*fb.xmap));
	if (!fb.xmap)
		die("out of memory");
	for (unsigned x = 0; x < fb.dst_w; x++)
		fb.xmap[x] = (unsigned)((uint64_t)x * w / fb.dst_w);
	memset(fb.map, 0, fb.size);
}

static void video_refresh(const void *data, unsigned width, unsigned height, size_t pitch)
{
	static uint32_t line[4096];
	unsigned previous = ~0u;

	frames_drawn++;
	if (!data || data == RETRO_HW_FRAME_BUFFER_VALID || !width || !height ||
	    width > 4096 || !fb.map)
		return;
	if (width != fb.src_w || height != fb.src_h)
		video_layout(width, height);

	for (unsigned y = 0; y < fb.dst_h; y++) {
		unsigned sy = (unsigned)((uint64_t)y * height / fb.dst_h);
		const uint8_t *src = (const uint8_t *)data + sy * pitch;
		uint8_t *dst = fb.map + (size_t)(fb.top + y) * fb.stride + fb.left * fb.bpp / 8;

		if (sy != previous) {
			for (unsigned x = 0; x < fb.dst_w; x++) {
				unsigned sx = fb.xmap[x], r, g, b;
				if (pixel_format == RETRO_PIXEL_FORMAT_XRGB8888) {
					line[x] = ((const uint32_t *)src)[sx] | 0xff000000u;
					continue;
				}
				uint16_t p = ((const uint16_t *)src)[sx];
				if (pixel_format == RETRO_PIXEL_FORMAT_RGB565) {
					r = p >> 11;
					g = (p >> 5) & 63;
					b = p & 31;
					g = (g << 2) | (g >> 4);
				} else {
					r = (p >> 10) & 31;
					g = (p >> 5) & 31;
					b = p & 31;
					g = (g << 3) | (g >> 2);
				}
				r = (r << 3) | (r >> 2);
				b = (b << 3) | (b >> 2);
				line[x] = 0xff000000u | r << 16 | g << 8 | b;
			}
			previous = sy;
		}
		if (fb.bpp == 32) {
			memcpy(dst, line, fb.dst_w * 4);
		} else {
			uint16_t *out = (uint16_t *)dst;
			for (unsigned x = 0; x < fb.dst_w; x++)
				out[x] = (uint16_t)((line[x] >> 8 & 0xf800) |
						    (line[x] >> 5 & 0x07e0) | (line[x] >> 3 & 0x1f));
		}
	}
}

static void video_dump(const char *path)
{
	FILE *file = fopen(path, "wb");
	if (!file || fb.bpp != 32)
		die("cannot write screenshot %s", path);
	fprintf(file, "P6\n%u %u\n255\n", fb.width, fb.height);
	for (unsigned y = 0; y < fb.height; y++)
		for (unsigned x = 0; x < fb.width; x++) {
			const uint8_t *p = fb.map + (size_t)y * fb.stride + x * 4;
			uint8_t rgb[3] = { p[2], p[1], p[0] };
			fwrite(rgb, 1, 3, file);
		}
	fclose(file);
}

/* ---- audio -------------------------------------------------------------- */
typedef struct _snd_pcm snd_pcm_t;
static struct {
	snd_pcm_t *pcm;
	int (*open)(snd_pcm_t **, const char *, int, int);
	int (*set_params)(snd_pcm_t *, int, int, unsigned, unsigned, int, unsigned);
	long (*writei)(snd_pcm_t *, const void *, unsigned long);
	int (*recover)(snd_pcm_t *, int, int);
	int (*close)(snd_pcm_t *);
} alsa;

static void audio_open(unsigned rate)
{
	void *lib = dlopen("libasound.so.2", RTLD_NOW);

	if (!lib)
		return;
	*(void **)&alsa.open = dlsym(lib, "snd_pcm_open");
	*(void **)&alsa.set_params = dlsym(lib, "snd_pcm_set_params");
	*(void **)&alsa.writei = dlsym(lib, "snd_pcm_writei");
	*(void **)&alsa.recover = dlsym(lib, "snd_pcm_recover");
	*(void **)&alsa.close = dlsym(lib, "snd_pcm_close");
	if (!alsa.open || !alsa.set_params || !alsa.writei || !alsa.recover || !alsa.close)
		return;
	if (alsa.open(&alsa.pcm, "default", 0 /* playback */, 0) < 0) {
		alsa.pcm = NULL;
	} else if (alsa.set_params(alsa.pcm, 2 /* S16_LE */, 3 /* RW interleaved */,
				   2, rate, 1 /* resample */, 80000 /* us */) < 0) {
		alsa.close(alsa.pcm);
		alsa.pcm = NULL;
	}
	if (!alsa.pcm)
		fputs("retrorun: audio unavailable, continuing silently\n", stderr);
}

static size_t audio_batch(const int16_t *data, size_t frames)
{
	static int16_t scaled[2048 * 2];
	size_t done = 0;

	while (alsa.pcm && done < frames) {
		size_t chunk = frames - done > 2048 ? 2048 : frames - done;
		for (size_t i = 0; i < chunk * 2; i++)
			scaled[i] = (int16_t)(data[done * 2 + i] * volume / 100);
		long written = alsa.writei(alsa.pcm, scaled, chunk);
		if (written < 0) {
			if (alsa.recover(alsa.pcm, (int)written, 1) < 0) {
				alsa.close(alsa.pcm);
				alsa.pcm = NULL;
			}
			continue;
		}
		done += (size_t)written;
	}
	return frames;
}

static void audio_sample(int16_t left, int16_t right)
{
	static int16_t buffer[512 * 2];
	static unsigned used;

	buffer[used * 2] = left;
	buffer[used * 2 + 1] = right;
	if (++used == 512) {
		audio_batch(buffer, used);
		used = 0;
	}
}

/* ---- input -------------------------------------------------------------- */
enum hotkey { HOT_NONE, HOT_QUIT, HOT_SAVE, HOT_LOAD, HOT_RESET };
enum { BTN_MENU = 16, BTN_VOLUP, BTN_VOLDOWN, BTN_POWER, BTN_TOTAL };

static const char *button_names[BTN_TOTAL] = {
	[RETRO_DEVICE_ID_JOYPAD_B] = "b", [RETRO_DEVICE_ID_JOYPAD_Y] = "y",
	[RETRO_DEVICE_ID_JOYPAD_SELECT] = "select", [RETRO_DEVICE_ID_JOYPAD_START] = "start",
	[RETRO_DEVICE_ID_JOYPAD_UP] = "up", [RETRO_DEVICE_ID_JOYPAD_DOWN] = "down",
	[RETRO_DEVICE_ID_JOYPAD_LEFT] = "left", [RETRO_DEVICE_ID_JOYPAD_RIGHT] = "right",
	[RETRO_DEVICE_ID_JOYPAD_A] = "a", [RETRO_DEVICE_ID_JOYPAD_X] = "x",
	[RETRO_DEVICE_ID_JOYPAD_L] = "l1", [RETRO_DEVICE_ID_JOYPAD_R] = "r1",
	[RETRO_DEVICE_ID_JOYPAD_L2] = "l2", [RETRO_DEVICE_ID_JOYPAD_R2] = "r2",
	[RETRO_DEVICE_ID_JOYPAD_L3] = "l3", [RETRO_DEVICE_ID_JOYPAD_R3] = "r3",
	[BTN_MENU] = "menu", [BTN_VOLUP] = "volup", [BTN_VOLDOWN] = "voldown",
	[BTN_POWER] = "power",
};

/* RG35XX Plus device tree codes, then a PC keyboard for development. */
static struct { int code, button; } keymap[96] = {
	{ 0x130, RETRO_DEVICE_ID_JOYPAD_A }, { 0x131, RETRO_DEVICE_ID_JOYPAD_B },
	{ 0x132, RETRO_DEVICE_ID_JOYPAD_X }, { 0x133, RETRO_DEVICE_ID_JOYPAD_Y },
	{ 0x134, RETRO_DEVICE_ID_JOYPAD_L }, { 0x135, RETRO_DEVICE_ID_JOYPAD_R },
	{ 0x136, RETRO_DEVICE_ID_JOYPAD_SELECT }, { 0x137, RETRO_DEVICE_ID_JOYPAD_START },
	{ 0x138, BTN_MENU }, { 0x139, RETRO_DEVICE_ID_JOYPAD_L3 },
	{ 0x13a, RETRO_DEVICE_ID_JOYPAD_L2 }, { 0x13b, RETRO_DEVICE_ID_JOYPAD_R2 },
	{ 0x13c, RETRO_DEVICE_ID_JOYPAD_R3 },
	{ KEY_VOLUMEUP, BTN_VOLUP }, { KEY_VOLUMEDOWN, BTN_VOLDOWN }, { KEY_POWER, BTN_POWER },
	{ BTN_DPAD_UP, RETRO_DEVICE_ID_JOYPAD_UP }, { BTN_DPAD_DOWN, RETRO_DEVICE_ID_JOYPAD_DOWN },
	{ BTN_DPAD_LEFT, RETRO_DEVICE_ID_JOYPAD_LEFT }, { BTN_DPAD_RIGHT, RETRO_DEVICE_ID_JOYPAD_RIGHT },
	{ KEY_UP, RETRO_DEVICE_ID_JOYPAD_UP }, { KEY_DOWN, RETRO_DEVICE_ID_JOYPAD_DOWN },
	{ KEY_LEFT, RETRO_DEVICE_ID_JOYPAD_LEFT }, { KEY_RIGHT, RETRO_DEVICE_ID_JOYPAD_RIGHT },
	{ KEY_X, RETRO_DEVICE_ID_JOYPAD_A }, { KEY_Z, RETRO_DEVICE_ID_JOYPAD_B },
	{ KEY_ENTER, RETRO_DEVICE_ID_JOYPAD_START }, { KEY_RIGHTSHIFT, RETRO_DEVICE_ID_JOYPAD_SELECT },
	{ KEY_ESC, BTN_MENU },
};
static unsigned keymap_len;
static int input_fds[MAX_INPUTS];
static unsigned input_count;
static bool pressed[BTN_TOTAL];
static enum hotkey hotkey;

/* controls.ini: "0x130 = a" lines override the defaults. */
static void controls_load(const char *path)
{
	char line[128], name[32];
	int code;
	FILE *file;

	while (keymap_len < sizeof(keymap) / sizeof(*keymap) && keymap[keymap_len].code)
		keymap_len++;
	if (!path || !(file = fopen(path, "r")))
		return;
	while (fgets(line, sizeof(line), file)) {
		if (sscanf(line, " %i = %31s", &code, name) != 2)
			continue;
		for (int button = 0; button < BTN_TOTAL; button++) {
			if (strcasecmp(button_names[button], name))
				continue;
			unsigned i = 0;
			while (i < keymap_len && keymap[i].code != code)
				i++;
			if (i == sizeof(keymap) / sizeof(*keymap))
				break;
			keymap[i].code = code;
			keymap[i].button = button;
			if (i == keymap_len)
				keymap_len++;
		}
	}
	fclose(file);
}

static void input_open(const char *directory)
{
	DIR *dir = opendir(directory);
	struct dirent *entry;
	char path[PATH_LEN];

	if (!dir)
		return;
	while ((entry = readdir(dir)) && input_count < MAX_INPUTS) {
		if (strncmp(entry->d_name, "event", 5))
			continue;
		snprintf(path, sizeof(path), "%s/%s", directory, entry->d_name);
		int fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
		if (fd >= 0)
			input_fds[input_count++] = fd;
	}
	closedir(dir);
}

static void volume_change(int step)
{
	volume += step;
	volume = volume < 0 ? 0 : volume > 100 ? 100 : volume;
	if (volume_file) {
		FILE *file = fopen(volume_file, "w");
		if (file) {
			fprintf(file, "%d\n", volume);
			fclose(file);
		}
	}
}

static void button_event(int button, bool down)
{
	bool was = pressed[button];

	pressed[button] = down;
	if (!down || was)
		return;
	if (button == BTN_VOLUP)
		volume_change(5);
	else if (button == BTN_VOLDOWN)
		volume_change(-5);
	else if (button == BTN_POWER)
		quit_requested = 1;
	else if (pressed[BTN_MENU]) {
		if (button == RETRO_DEVICE_ID_JOYPAD_START)
			hotkey = HOT_QUIT;
		else if (button == RETRO_DEVICE_ID_JOYPAD_R)
			hotkey = HOT_SAVE;
		else if (button == RETRO_DEVICE_ID_JOYPAD_L)
			hotkey = HOT_LOAD;
		else if (button == RETRO_DEVICE_ID_JOYPAD_SELECT)
			hotkey = HOT_RESET;
	}
}

static void input_poll(void)
{
	struct input_event events[32];

	for (unsigned i = 0; i < input_count; i++) {
		ssize_t size;
		while ((size = read(input_fds[i], events, sizeof(events))) > 0) {
			for (size_t e = 0; e < (size_t)size / sizeof(*events); e++) {
				const struct input_event *ev = &events[e];
				if (ev->type == EV_KEY && ev->value != 2) {
					for (unsigned k = 0; k < keymap_len; k++)
						if (keymap[k].code == ev->code)
							button_event(keymap[k].button, ev->value);
				} else if (ev->type == EV_ABS && ev->code == ABS_HAT0X) {
					button_event(RETRO_DEVICE_ID_JOYPAD_LEFT, ev->value < 0);
					button_event(RETRO_DEVICE_ID_JOYPAD_RIGHT, ev->value > 0);
				} else if (ev->type == EV_ABS && ev->code == ABS_HAT0Y) {
					button_event(RETRO_DEVICE_ID_JOYPAD_UP, ev->value < 0);
					button_event(RETRO_DEVICE_ID_JOYPAD_DOWN, ev->value > 0);
				}
			}
		}
	}
}

static int16_t input_state(unsigned port, unsigned device, unsigned index, unsigned id)
{
	(void)index;
	if (port || (device & RETRO_DEVICE_MASK) != RETRO_DEVICE_JOYPAD || pressed[BTN_MENU])
		return 0;
	if (id == RETRO_DEVICE_ID_JOYPAD_MASK) {
		int16_t mask = 0;
		for (unsigned i = 0; i < 16; i++)
			mask |= (int16_t)(pressed[i] << i);
		return mask;
	}
	return id < 16 && pressed[id];
}

/* ---- environment -------------------------------------------------------- */
static void core_log(enum retro_log_level level, const char *format, ...)
{
	va_list args;
	if (level < RETRO_LOG_INFO)
		return;
	va_start(args, format);
	vfprintf(stderr, format, args);
	va_end(args);
}

static bool environment(unsigned command, void *data)
{
	switch (command) {
	case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
		*(const char **)data = system_dir;
		return true;
	case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
		*(const char **)data = save_dir;
		return true;
	case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
		pixel_format = *(const enum retro_pixel_format *)data;
		return pixel_format <= RETRO_PIXEL_FORMAT_RGB565;
	case RETRO_ENVIRONMENT_GET_CAN_DUPE:
		*(bool *)data = true;
		return true;
	case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
		((struct retro_log_callback *)data)->log = core_log;
		return true;
	case RETRO_ENVIRONMENT_GET_VARIABLE:
		((struct retro_variable *)data)->value = NULL;
		return false;
	case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
		*(bool *)data = false;
		return true;
	case RETRO_ENVIRONMENT_SET_GEOMETRY:
		av.geometry = *(const struct retro_game_geometry *)data;
		fb.src_w = 0;
		return true;
	case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO:
		av = *(const struct retro_system_av_info *)data;
		fb.src_w = 0;
		return true;
	case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS:
		return true;
	case RETRO_ENVIRONMENT_SHUTDOWN:
		shutdown_requested = true;
		return true;
	default:
		return false;
	}
}

/* ---- files -------------------------------------------------------------- */
static void *read_file(const char *path, size_t *size)
{
	FILE *file = fopen(path, "rb");
	void *data = NULL;
	long length;

	if (!file)
		return NULL;
	if (!fseek(file, 0, SEEK_END) && (length = ftell(file)) > 0 &&
	    !fseek(file, 0, SEEK_SET) && (data = malloc((size_t)length))) {
		if (fread(data, 1, (size_t)length, file) == (size_t)length) {
			*size = (size_t)length;
		} else {
			free(data);
			data = NULL;
		}
	}
	fclose(file);
	return data;
}

/* Write through a temporary file so a power cut cannot truncate a save. */
static bool write_file(const char *path, const void *data, size_t size)
{
	char temporary[PATH_LEN + 8];
	snprintf(temporary, sizeof(temporary), "%s.tmp", path);
	FILE *file = fopen(temporary, "wb");

	if (!file)
		return false;
	bool ok = fwrite(data, 1, size, file) == size;
	ok = !fflush(file) && !fsync(fileno(file)) && ok;
	ok = !fclose(file) && ok;
	return ok && !rename(temporary, path);
}

static uint32_t checksum(const uint8_t *data, size_t size)
{
	uint32_t hash = 2166136261u;
	while (size--)
		hash = (hash ^ *data++) * 16777619u;
	return hash;
}

static uint32_t sram_sum;

static void sram_load(const char *path)
{
	void *memory = core.get_memory_data(RETRO_MEMORY_SAVE_RAM);
	size_t size = core.get_memory_size(RETRO_MEMORY_SAVE_RAM), length = 0;
	void *data;

	if (!memory || !size)
		return;
	if ((data = read_file(path, &length))) {
		memcpy(memory, data, length < size ? length : size);
		free(data);
	}
	sram_sum = checksum(memory, size);
}

static void sram_save(const char *path)
{
	void *memory = core.get_memory_data(RETRO_MEMORY_SAVE_RAM);
	size_t size = core.get_memory_size(RETRO_MEMORY_SAVE_RAM);

	if (!memory || !size || checksum(memory, size) == sram_sum)
		return;
	if (write_file(path, memory, size))
		sram_sum = checksum(memory, size);
	else
		fprintf(stderr, "retrorun: cannot write %s\n", path);
}

static void state_save(const char *path)
{
	size_t size = core.serialize_size();
	void *data = size ? malloc(size) : NULL;

	if (data && core.serialize(data, size) && write_file(path, data, size))
		fprintf(stderr, "retrorun: state saved to %s\n", path);
	free(data);
}

static void state_load(const char *path)
{
	size_t size = 0;
	void *data = read_file(path, &size);

	if (data && core.unserialize(data, size))
		fprintf(stderr, "retrorun: state loaded from %s\n", path);
	free(data);
}

/* ------------------------------------------------------------------------- */
static void on_signal(int signal_number)
{
	(void)signal_number;
	quit_requested = 1;
}

#define SYMBOL(field, name) do { \
	*(void **)&core.field = dlsym(core.handle, name); \
	if (!core.field) die("core lacks %s", name); \
} while (0)

static void core_open(const char *path)
{
	core.handle = dlopen(path, RTLD_NOW | RTLD_LOCAL);
	if (!core.handle)
		die("%s", dlerror());
	SYMBOL(init, "retro_init");
	SYMBOL(deinit, "retro_deinit");
	SYMBOL(get_system_info, "retro_get_system_info");
	SYMBOL(get_system_av_info, "retro_get_system_av_info");
	SYMBOL(set_environment, "retro_set_environment");
	SYMBOL(set_video_refresh, "retro_set_video_refresh");
	SYMBOL(set_audio_sample, "retro_set_audio_sample");
	SYMBOL(set_audio_sample_batch, "retro_set_audio_sample_batch");
	SYMBOL(set_input_poll, "retro_set_input_poll");
	SYMBOL(set_input_state, "retro_set_input_state");
	SYMBOL(run, "retro_run");
	SYMBOL(reset, "retro_reset");
	SYMBOL(serialize_size, "retro_serialize_size");
	SYMBOL(serialize, "retro_serialize");
	SYMBOL(unserialize, "retro_unserialize");
	SYMBOL(load_game, "retro_load_game");
	SYMBOL(unload_game, "retro_unload_game");
	SYMBOL(get_memory_data, "retro_get_memory_data");
	SYMBOL(get_memory_size, "retro_get_memory_size");
}

int main(int argc, char **argv)
{
	static const struct option options[] = {
		{ "core", 1, 0, 'c' }, { "rom", 1, 0, 'r' }, { "save-dir", 1, 0, 's' },
		{ "state-dir", 1, 0, 't' }, { "system-dir", 1, 0, 'y' },
		{ "volume-file", 1, 0, 'v' }, { "controls", 1, 0, 'k' }, { "fb", 1, 0, 'f' },
		{ "input-dir", 1, 0, 'i' }, { "frames", 1, 0, 'n' }, { "dump", 1, 0, 'd' },
		{ "no-audio", 0, 0, 'q' }, { "probe", 0, 0, 'p' }, { 0, 0, 0, 0 } };
	const char *core_path = NULL, *rom_path = NULL, *fb_path = "/dev/fb0";
	const char *input_dir = "/dev/input", *dump_path = NULL;
	unsigned long max_frames = 0;
	bool audio = true, probe = false;
	int option;

	while ((option = getopt_long(argc, argv, "", options, NULL)) != -1) {
		switch (option) {
		case 'c': core_path = optarg; break;
		case 'r': rom_path = optarg; break;
		case 's': save_dir = optarg; break;
		case 't': state_dir = optarg; break;
		case 'y': system_dir = optarg; break;
		case 'v': volume_file = optarg; break;
		case 'k': controls_file = optarg; break;
		case 'f': fb_path = optarg; break;
		case 'i': input_dir = optarg; break;
		case 'n': max_frames = strtoul(optarg, NULL, 10); break;
		case 'd': dump_path = optarg; break;
		case 'q': audio = false; break;
		case 'p': probe = true; break;
		default: die("unknown option");
		}
	}
	if (probe && core_path) {	/* does the core load on this system? */
		struct retro_system_info info = { 0 };
		core_open(core_path);
		core.get_system_info(&info);
		printf("%s %s [%s]\n", info.library_name, info.library_version,
		       info.valid_extensions ? info.valid_extensions : "");
		return 0;
	}
	if (!core_path || !rom_path)
		die("usage: retrorun --core CORE.so --rom FILE [options]");

	if (volume_file) {
		FILE *file = fopen(volume_file, "r");
		if (file) {
			if (fscanf(file, "%d", &volume) != 1 || volume < 0 || volume > 100)
				volume = 70;
			fclose(file);
		}
	}
	controls_load(controls_file);
	signal(SIGINT, on_signal);
	signal(SIGTERM, on_signal);

	core_open(core_path);
	core.set_environment(environment);
	core.init();
	core.set_video_refresh(video_refresh);
	core.set_audio_sample(audio_sample);
	core.set_audio_sample_batch(audio_batch);
	core.set_input_poll(input_poll);
	core.set_input_state(input_state);

	struct retro_system_info info = { 0 };
	struct retro_game_info game = { .path = rom_path };
	void *rom = NULL;
	core.get_system_info(&info);
	if (!info.need_fullpath) {
		if (!(rom = read_file(rom_path, &game.size)))
			die("cannot read %s", rom_path);
		game.data = rom;
	}

	video_open(fb_path);
	if (!core.load_game(&game))
		die("the core rejected %s", rom_path);
	core.get_system_av_info(&av);

	/* <dir>/<rom name without extension>.{srm,state} */
	char name[PATH_LEN], sram_path[PATH_LEN], state_path[PATH_LEN];
	snprintf(name, sizeof(name), "%s", rom_path);
	char *base = basename(name), *dot = strrchr(base, '.');
	if (dot)
		*dot = '\0';
	snprintf(sram_path, sizeof(sram_path), "%s/%s.srm", save_dir, base);
	snprintf(state_path, sizeof(state_path), "%s/%s.state", state_dir, base);

	sram_load(sram_path);
	input_open(input_dir);
	if (audio)
		audio_open((unsigned)(av.timing.sample_rate + 0.5));

	double fps = av.timing.fps > 1 ? av.timing.fps : 60.0;
	struct timespec next;
	clock_gettime(CLOCK_MONOTONIC, &next);

	for (unsigned long frame = 0; !quit_requested && !shutdown_requested &&
	     (!max_frames || frame < max_frames); frame++) {
		core.run();
		switch (hotkey) {
		case HOT_QUIT: quit_requested = 1; break;
		case HOT_SAVE: state_save(state_path); break;
		case HOT_LOAD: state_load(state_path); break;
		case HOT_RESET: core.reset(); break;
		default: break;
		}
		hotkey = HOT_NONE;
		if (frame % 600 == 599)
			sram_save(sram_path);

		/* Pace by the clock; blocking audio writes simply absorb the wait. */
		struct timespec now;
		long period = (long)(1e9 / fps);
		next.tv_nsec += period;
		while (next.tv_nsec >= 1000000000L) {
			next.tv_nsec -= 1000000000L;
			next.tv_sec++;
		}
		clock_gettime(CLOCK_MONOTONIC, &now);
		if (now.tv_sec > next.tv_sec ||
		    (now.tv_sec == next.tv_sec && now.tv_nsec > next.tv_nsec))
			next = now;	/* running behind: do not try to catch up */
		else if (!max_frames)
			clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL);
	}

	sram_save(sram_path);
	if (dump_path)
		video_dump(dump_path);
	printf("retrorun: ran %lu frames\n", frames_drawn);

	core.unload_game();
	core.deinit();
	if (alsa.pcm)
		alsa.close(alsa.pcm);
	free(rom);
	free(fb.xmap);
	return 0;
}
