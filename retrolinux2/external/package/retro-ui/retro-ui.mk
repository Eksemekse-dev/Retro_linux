################################################################################
#
# retro-ui
#
################################################################################

RETRO_UI_VERSION = 2.0
RETRO_UI_SITE = $(BR2_EXTERNAL_RETROLINUX2_PATH)/../frontend
RETRO_UI_SITE_METHOD = local
RETRO_UI_LICENSE = MIT
RETRO_UI_DEPENDENCIES = python3 sdl2 sdl2_ttf

define RETRO_UI_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/main.py $(TARGET_DIR)/usr/bin/retro-ui
	mkdir -p $(TARGET_DIR)/usr/lib/retroui/retroui
	$(INSTALL) -m 0644 $(@D)/retroui/*.py $(@D)/retroui/font.dat \
		$(TARGET_DIR)/usr/lib/retroui/retroui/
	$(INSTALL) -D -m 0755 $(@D)/ios_files_agent.py $(TARGET_DIR)/usr/bin/retro-ios-files
	$(INSTALL) -D -m 0755 $(BR2_EXTERNAL_RETROLINUX2_PATH)/../scripts/refresh-port-permissions.sh \
		$(TARGET_DIR)/usr/bin/retro-refresh-ports
	$(INSTALL) -D -m 0755 $(BR2_EXTERNAL_RETROLINUX2_PATH)/../scripts/x11-launch.sh \
		$(TARGET_DIR)/usr/bin/retro-x11-launch
	$(INSTALL) -D -m 0755 $(BR2_EXTERNAL_RETROLINUX2_PATH)/../scripts/browser.sh \
		$(TARGET_DIR)/usr/bin/retro-browser
	printf '#!/bin/sh\nPYTHONPATH=/usr/lib/retroui exec python3 -m retroui.netcheck "$$@"\n' \
		> $(TARGET_DIR)/usr/bin/retro-net-test
	chmod 0755 $(TARGET_DIR)/usr/bin/retro-net-test
	mkdir -p $(TARGET_DIR)/usr/lib/retro-linux
	$(INSTALL) -D -m 0644 $(@D)/app_runner.py \
		$(TARGET_DIR)/usr/lib/retro-linux/app_runner.py
	$(INSTALL) -D -m 0755 $(@D)/http_socks_bridge.py \
		$(TARGET_DIR)/usr/lib/retro-linux/http_socks_bridge.py
	$(INSTALL) -D -m 0755 $(@D)/emulator_manager.py \
		$(TARGET_DIR)/usr/lib/retro-linux/emulator_manager.py
	$(INSTALL) -D -m 0755 $(@D)/emulator_manager.py \
		$(TARGET_DIR)/usr/bin/retro-emulators
	$(INSTALL) -D -m 0755 $(BR2_EXTERNAL_RETROLINUX2_PATH)/../scripts/run-app.sh \
		$(TARGET_DIR)/usr/bin/retro-run-app
endef

$(eval $(generic-package))
