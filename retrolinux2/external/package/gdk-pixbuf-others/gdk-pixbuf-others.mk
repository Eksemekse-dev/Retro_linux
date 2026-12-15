################################################################################
# NetSurf's GTK build compiles its icon (an .xpm file) into a resource with the
# host gdk-pixbuf. Since gdk-pixbuf 2.42 the XPM loader is off unless asked for.
################################################################################

HOST_GDK_PIXBUF_CONF_OPTS += -Dothers=enabled
GDK_PIXBUF_CONF_OPTS += -Dothers=enabled
