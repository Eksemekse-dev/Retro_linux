LIBIMOBILEDEVICE_VERSION = 1.4.0
LIBIMOBILEDEVICE_SOURCE = libimobiledevice-$(LIBIMOBILEDEVICE_VERSION).tar.bz2
LIBIMOBILEDEVICE_SITE = https://github.com/libimobiledevice/libimobiledevice/releases/download/$(LIBIMOBILEDEVICE_VERSION)
LIBIMOBILEDEVICE_LICENSE = LGPL-2.1+
LIBIMOBILEDEVICE_INSTALL_STAGING = YES
LIBIMOBILEDEVICE_DEPENDENCIES = host-pkgconf libplist-limd libimobiledevice-glue libusbmuxd libtatsu openssl
LIBIMOBILEDEVICE_CONF_OPTS = --without-cython

$(eval $(autotools-package))
