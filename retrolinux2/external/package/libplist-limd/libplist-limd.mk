LIBPLIST_LIMD_VERSION = 2.7.0
LIBPLIST_LIMD_SOURCE = libplist-$(LIBPLIST_LIMD_VERSION).tar.bz2
LIBPLIST_LIMD_SITE = https://github.com/libimobiledevice/libplist/releases/download/$(LIBPLIST_LIMD_VERSION)
LIBPLIST_LIMD_LICENSE = LGPL-2.1+
LIBPLIST_LIMD_INSTALL_STAGING = YES
LIBPLIST_LIMD_DEPENDENCIES = host-pkgconf
LIBPLIST_LIMD_CONF_OPTS = --without-cython

$(eval $(autotools-package))
