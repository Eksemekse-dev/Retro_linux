LIBTATSU_VERSION = 1.0.5
LIBTATSU_SOURCE = libtatsu-$(LIBTATSU_VERSION).tar.bz2
LIBTATSU_SITE = https://github.com/libimobiledevice/libtatsu/releases/download/$(LIBTATSU_VERSION)
LIBTATSU_LICENSE = LGPL-2.1+
LIBTATSU_INSTALL_STAGING = YES
LIBTATSU_DEPENDENCIES = host-pkgconf libplist-limd libcurl

$(eval $(autotools-package))
