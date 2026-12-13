################################################################################
#
# retro-ui
#
################################################################################

RETRO_UI_VERSION = 1.0
RETRO_UI_SITE = $(BR2_EXTERNAL_RETROLINUX2_PATH)/../frontend
RETRO_UI_SITE_METHOD = local
RETRO_UI_LICENSE = MIT
RETRO_UI_DEPENDENCIES = python3 sdl2 sdl2_ttf

define RETRO_UI_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/main.py $(TARGET_DIR)/usr/bin/retro-ui
endef

$(eval $(generic-package))
