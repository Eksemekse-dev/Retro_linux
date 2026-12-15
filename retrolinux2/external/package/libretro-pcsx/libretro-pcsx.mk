################################################################################
#
# libretro-pcsx
#
################################################################################

LIBRETRO_PCSX_VERSION = 739260736b4d6ab22921ffd2391762476199c434
LIBRETRO_PCSX_SITE = https://github.com/libretro/pcsx_rearmed.git
LIBRETRO_PCSX_SITE_METHOD = git
LIBRETRO_PCSX_LICENSE = GPL-2.0+
LIBRETRO_PCSX_LICENSE_FILES = COPYING

define LIBRETRO_PCSX_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D) -f Makefile.libretro platform=unix \
		CC="$(TARGET_CC)" CXX="$(TARGET_CXX)" AR="$(TARGET_AR)"
endef

define LIBRETRO_PCSX_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/pcsx_rearmed_libretro.so $(TARGET_DIR)/usr/lib/libretro/pcsx_rearmed_libretro.so
endef

$(eval $(generic-package))
