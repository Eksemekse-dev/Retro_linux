################################################################################
#
# libretro-mgba
#
################################################################################

LIBRETRO_MGBA_VERSION = 0756cfb071bf1031b60777cfa02efa360a015c32
LIBRETRO_MGBA_SITE = https://github.com/libretro/mgba.git
LIBRETRO_MGBA_SITE_METHOD = git
LIBRETRO_MGBA_LICENSE = MPL-2.0
LIBRETRO_MGBA_LICENSE_FILES = LICENSE
LIBRETRO_MGBA_SUPPORTS_IN_SOURCE_BUILD = NO
LIBRETRO_MGBA_CONF_OPTS = \
	-DBUILD_LIBRETRO=ON \
	-DSKIP_LIBRARY=ON \
	-DBUILD_QT=OFF \
	-DBUILD_SDL=OFF \
	-DDISABLE_DEPS=ON

define LIBRETRO_MGBA_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(LIBRETRO_MGBA_BUILDDIR)/mgba_libretro.so \
		$(TARGET_DIR)/usr/lib/libretro/mgba_libretro.so
endef

$(eval $(cmake-package))
