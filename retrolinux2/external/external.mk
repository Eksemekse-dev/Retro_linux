# Retro Linux 2.0 Buildroot external packages
include $(sort $(wildcard $(BR2_EXTERNAL_RETROLINUX2_PATH)/package/*/*.mk))
