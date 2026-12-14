################################################################################
# PPSSPP standalone PSP emulator, based on the H700 KNULLI package recipe.
################################################################################

PPSSPP_VERSION = v1.19.3
PPSSPP_SITE = https://github.com/hrydgard/ppsspp.git
PPSSPP_SITE_METHOD = git
PPSSPP_GIT_SUBMODULES = YES
PPSSPP_LICENSE = GPL-2.0
PPSSPP_DEPENDENCIES = sdl2 sdl2_ttf libzip mali-g31-fbdev

PPSSPP_CONF_OPTS = \
	-DCMAKE_BUILD_TYPE=Release \
	-DBUILD_SHARED_LIBS=OFF \
	-DCMAKE_SYSTEM_NAME=Linux \
	-DUSE_SYSTEM_FFMPEG=OFF \
	-DUSE_FFMPEG=OFF \
	-DUSE_SYSTEM_LIBZIP=ON \
	-DUSE_SYSTEM_SNAPPY=OFF \
	-DUSING_FBDEV=ON \
	-DUSING_GLES2=ON \
	-DUSING_EGL=OFF \
	-DUSING_X11_VULKAN=OFF \
	-DUSE_WAYLAND_WSI=OFF \
	-DVULKAN=OFF \
	-DUSE_DISCORD=OFF \
	-DANDROID=OFF \
	-DWIN32=OFF \
	-DAPPLE=OFF \
	-DUNITTEST=OFF \
	-DSIMULATOR=OFF \
	-DUSING_QT_UI=OFF \
	-DHEADLESS=ON \
	-DMOBILE_DEVICE=OFF \
	-DENABLE_CTEST=OFF \
	-DCMAKE_DISABLE_FIND_PACKAGE_SDL2_ttf=ON \
	-DARM=ON \
	-DARM64=ON

define PPSSPP_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/PPSSPPSDL $(TARGET_DIR)/usr/bin/PPSSPP
	mkdir -p $(TARGET_DIR)/usr/share/ppsspp
	cp -a $(@D)/assets $(TARGET_DIR)/usr/share/ppsspp/PPSSPP
endef

$(eval $(cmake-package))
