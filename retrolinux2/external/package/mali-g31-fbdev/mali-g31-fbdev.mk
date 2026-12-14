################################################################################
# Mali G31 fbdev user-space driver (same pinned source used by KNULLI H700).
################################################################################

MALI_G31_FBDEV_VERSION = e992dcf03183862410dcb26ab3d596b7b207ce34
MALI_G31_FBDEV_SITE = $(call github,ben-willmore,t507_gpu_drivers,$(MALI_G31_FBDEV_VERSION))
MALI_G31_FBDEV_LICENSE = Proprietary
MALI_G31_FBDEV_LICENSE_FILES = END_USER_LICENCE_AGREEMENT.txt
MALI_G31_FBDEV_INSTALL_STAGING = YES
MALI_G31_FBDEV_PROVIDES = libegl libgles

ifeq ($(BR2_aarch64),y)
MALI_G31_FBDEV_LIBDIR = aarch64-linux-gnu-7.4.1/lib64
else
$(error Mali-G31 fbdev package currently supports AArch64 only)
endif

define MALI_G31_FBDEV_INSTALL_STAGING_CMDS
	mkdir -p $(STAGING_DIR)/usr/lib/pkgconfig $(STAGING_DIR)/usr/include/EGL
	cp -a $(@D)/include/. $(STAGING_DIR)/usr/include/
	cp -a $(@D)/fbdev/include/EGL/. $(STAGING_DIR)/usr/include/EGL/
	cp -a $(@D)/fbdev/mali-g31/$(MALI_G31_FBDEV_LIBDIR)/. $(STAGING_DIR)/usr/lib/
	printf '%s\n' 'prefix=/usr' 'exec_prefix=$${prefix}' 'libdir=$${exec_prefix}/lib' 'includedir=$${prefix}/include' 'Name: egl' 'Description: Mali EGL' 'Version: 1.4' 'Libs: -L$${libdir} -lEGL -lGLESv2 -lmali' 'Cflags: -I$${includedir}' > $(STAGING_DIR)/usr/lib/pkgconfig/egl.pc
	printf '%s\n' 'prefix=/usr' 'exec_prefix=$${prefix}' 'libdir=$${exec_prefix}/lib' 'includedir=$${prefix}/include' 'Name: glesv2' 'Description: Mali GLESv2' 'Version: 2.0' 'Libs: -L$${libdir} -lGLESv2 -lGLESv1_CM -lmali' 'Cflags: -I$${includedir}' > $(STAGING_DIR)/usr/lib/pkgconfig/glesv2.pc
endef

define MALI_G31_FBDEV_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/usr/lib
	cp -a $(@D)/fbdev/mali-g31/$(MALI_G31_FBDEV_LIBDIR)/. $(TARGET_DIR)/usr/lib/
endef

$(eval $(generic-package))
