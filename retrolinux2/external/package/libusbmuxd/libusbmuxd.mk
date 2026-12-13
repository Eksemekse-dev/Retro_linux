LIBUSBMUXD_VERSION = 2.1.1
LIBUSBMUXD_SOURCE = libusbmuxd-$(LIBUSBMUXD_VERSION).tar.bz2
LIBUSBMUXD_SITE = https://github.com/libimobiledevice/libusbmuxd/releases/download/$(LIBUSBMUXD_VERSION)
LIBUSBMUXD_LICENSE = LGPL-2.1+
LIBUSBMUXD_INSTALL_STAGING = YES
LIBUSBMUXD_DEPENDENCIES = host-pkgconf libplist-limd libimobiledevice-glue

$(eval $(autotools-package))
