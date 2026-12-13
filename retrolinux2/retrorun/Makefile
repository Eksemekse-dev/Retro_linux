CC ?= cc
CFLAGS ?= -O2
PREFIX ?= /usr

retrorun: retrorun.c libretro.h
	$(CC) $(CFLAGS) -std=gnu11 -Wall -Wextra -o $@ retrorun.c $(LDFLAGS) -ldl

install: retrorun
	install -D -m 0755 retrorun $(DESTDIR)$(PREFIX)/bin/retrorun

clean:
	rm -f retrorun
