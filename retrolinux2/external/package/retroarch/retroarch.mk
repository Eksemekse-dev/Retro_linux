################################################################################
# Minimal RetroArch build for H700 fbdev + Mali-G31 EGL/GLES.
################################################################################

RETROARCH_VERSION = v1.22.2
RETROARCH_SITE = $(call github,libretro,RetroArch,$(RETROARCH_VERSION))
RETROARCH_LICENSE = GPL-3.0+
RETROARCH_LICENSE_FILES = COPYING
RETROARCH_DEPENDENCIES = host-pkgconf zlib alsa-lib mali-g31-fbdev

define RETROARCH_CONFIGURE_CMDS
	(cd $(@D); rm -f config.cache; \
		$(TARGET_CONFIGURE_ARGS) $(TARGET_CONFIGURE_OPTS) \
		CFLAGS="$(TARGET_CFLAGS)" LDFLAGS="$(TARGET_LDFLAGS)" \
		./configure --prefix=/usr \
		--disable-oss --enable-zlib --disable-qt --enable-threads \
		--enable-rgui --disable-ozone --disable-xmb --disable-discord \
		--disable-networking --disable-translate --disable-cdrom \
		--disable-ffmpeg --disable-sdl --disable-sdl2 \
		--disable-x11 --disable-wayland --disable-kms \
		--enable-alsa --disable-pulse --disable-freetype \
		--enable-opengles --enable-egl --disable-vulkan)
endef

define RETROARCH_BUILD_CMDS
	$(TARGET_CONFIGURE_OPTS) $(MAKE) -C $(@D)
endef

define RETROARCH_INSTALL_TARGET_CMDS
	$(MAKE) -C $(@D) DESTDIR=$(TARGET_DIR) install
endef

$(eval $(generic-package))
