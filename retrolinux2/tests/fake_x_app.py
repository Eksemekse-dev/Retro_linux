#!/usr/bin/env python3
"""A stand-in for the browser in tests: one window that reports X events."""
import ctypes
import os

x = ctypes.CDLL("libX11.so.6")
pointer, ulong, integer = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int


class Event(ctypes.Structure):
    _fields_ = [("type", integer), ("serial", ulong), ("send_event", integer), ("display", pointer),
                ("window", ulong), ("root", ulong), ("subwindow", ulong), ("time", ulong),
                ("x", integer), ("y", integer), ("x_root", integer), ("y_root", integer),
                ("state", ctypes.c_uint), ("detail", ctypes.c_uint), ("pad", ctypes.c_byte * 128)]


x.XOpenDisplay.restype = pointer
x.XDefaultRootWindow.restype = x.XCreateSimpleWindow.restype = x.XLookupKeysym.restype = ulong
x.XDefaultRootWindow.argtypes = x.XFlush.argtypes = [pointer]
x.XCreateSimpleWindow.argtypes = [pointer, ulong, integer, integer, integer, integer, integer, ulong, ulong]
x.XSelectInput.argtypes = [pointer, ulong, ctypes.c_long]
x.XMapWindow.argtypes = [pointer, ulong]
x.XNextEvent.argtypes = x.XLookupKeysym.argtypes = [pointer, pointer]
x.XLookupKeysym.argtypes = [pointer, integer]

display = x.XOpenDisplay(os.environ["DISPLAY"].encode())
assert display, "no display"
window = x.XCreateSimpleWindow(display, x.XDefaultRootWindow(display), 0, 0, 640, 480, 0, 0, 0x3366CC)
x.XSelectInput(display, window, 1 | 2 | 4 | 8)  # key and button, press and release
x.XMapWindow(display, window)
x.XFlush(display)
print("ready", flush=True)
event = Event()
while True:
    x.XNextEvent(display, ctypes.byref(event))
    if event.type == 2:
        level = 1 if event.state & 1 else 0
        print(f"key 0x{x.XLookupKeysym(ctypes.byref(event), level):x}", flush=True)
    elif event.type in (4, 5):
        print(f"button {event.detail} {'down' if event.type == 4 else 'up'} "
              f"at {event.x_root},{event.y_root}", flush=True)
