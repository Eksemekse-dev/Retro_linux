USBMUXD_VERSION = 78a75a31a6c016782a7aeb82cc14b331a7adbc83
USBMUXD_SITE = $(call github,libimobiledevice,usbmuxd,$(USBMUXD_VERSION))
USBMUXD_LICENSE = GPL-2.0 or GPL-3.0
USBMUXD_DEPENDENCIES = host-pkgconf libusb libplist-limd libimobiledevice libimobiledevice-glue
USBMUXD_AUTORECONF = YES
USBMUXD_CONF_OPTS = --without-udev --without-systemd

# A git snapshot has no version file; configure.ac needs one.
define USBMUXD_SET_VERSION
	echo 1.1.1 > $(@D)/.tarball-version
endef
USBMUXD_POST_EXTRACT_HOOKS += USBMUXD_SET_VERSION

$(eval $(autotools-package))
