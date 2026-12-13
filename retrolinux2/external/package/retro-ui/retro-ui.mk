################################################################################
#
# retro-ui
#
################################################################################

RETRO_UI_VERSION = 2.0
RETRO_UI_SITE = $(BR2_EXTERNAL_RETROLINUX2_PATH)/../frontend
RETRO_UI_SITE_METHOD = local
RETRO_UI_LICENSE = MIT
RETRO_UI_DEPENDENCIES = python3

define RETRO_UI_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/main.py $(TARGET_DIR)/usr/bin/retro-ui
	mkdir -p $(TARGET_DIR)/usr/lib/retroui/retroui
	$(INSTALL) -m 0644 $(@D)/retroui/*.py $(@D)/retroui/font.dat \
		$(TARGET_DIR)/usr/lib/retroui/retroui/
	$(INSTALL) -D -m 0755 $(BR2_EXTERNAL_RETROLINUX2_PATH)/../scripts/refresh-port-permissions.sh \
		$(TARGET_DIR)/usr/bin/retro-refresh-ports
endef

$(eval $(generic-package))
