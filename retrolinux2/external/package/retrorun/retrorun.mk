################################################################################
#
# retrorun
#
################################################################################

RETRORUN_VERSION = 1.0
RETRORUN_SITE = $(BR2_EXTERNAL_RETROLINUX2_PATH)/../retrorun
RETRORUN_SITE_METHOD = local
RETRORUN_LICENSE = MIT

define RETRORUN_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D) clean
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D) CC="$(TARGET_CC)" CFLAGS="$(TARGET_CFLAGS)" \
		LDFLAGS="$(TARGET_LDFLAGS)"
endef

define RETRORUN_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/retrorun $(TARGET_DIR)/usr/bin/retrorun
endef

$(eval $(generic-package))
