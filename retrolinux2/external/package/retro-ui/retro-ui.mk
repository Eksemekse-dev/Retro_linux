################################################################################
#
# retro-ui
#
################################################################################

RETRO_UI_VERSION = 1.0
RETRO_UI_SITE = $(BR2_EXTERNAL_RETROLINUX2_PATH)/..
RETRO_UI_SITE_METHOD = local
RETRO_UI_LICENSE = MIT
RETRO_UI_DEPENDENCIES = python3 sdl2 sdl2_ttf

define RETRO_UI_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/frontend/main.py $(TARGET_DIR)/usr/bin/retro-ui
	$(INSTALL) -D -m 0644 $(@D)/frontend/app_runner.py $(TARGET_DIR)/usr/lib/retro-linux/app_runner.py
	$(INSTALL) -D -m 0755 $(@D)/frontend/emulator_manager.py $(TARGET_DIR)/usr/lib/retro-linux/emulator_manager.py
	$(INSTALL) -D -m 0755 $(@D)/frontend/emulator_manager.py $(TARGET_DIR)/usr/bin/retro-emulators
	$(INSTALL) -D -m 0755 $(@D)/scripts/run-app.sh $(TARGET_DIR)/usr/bin/retro-run-app
endef

$(eval $(generic-package))
