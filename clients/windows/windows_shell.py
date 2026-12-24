"""Windows notification area and visible-app names. No hooks or screen reads."""
from __future__ import annotations

import ctypes as c
from ctypes import wintypes as w
import ntpath
import os
import sys


def _api(dll, name, result, *args):
    fn = getattr(dll, name)
    fn.argtypes = args
    fn.restype = result
    return fn


def app_names() -> list[str]:
    """Only called on user request. Never fetch titles or retain full paths."""
    if sys.platform != "win32":
        return []
    user, kernel = c.WinDLL("user32"), c.WinDLL("kernel32")
    callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    visible = _api(user, "IsWindowVisible", w.BOOL, w.HWND)
    pid_for = _api(user, "GetWindowThreadProcessId", w.DWORD, w.HWND, c.POINTER(w.DWORD))
    open_process = _api(kernel, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
    image = _api(kernel, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD,
                 w.LPWSTR, c.POINTER(w.DWORD))
    close = _api(kernel, "CloseHandle", w.BOOL, w.HANDLE)
    names, seen = set(), {os.getpid()}

    @callback
    def collect(hwnd, _):
        pid = w.DWORD()
        if visible(hwnd) and pid_for(hwnd, c.byref(pid)) and pid.value not in seen:
            seen.add(pid.value)
            handle = open_process(0x1000, False, pid.value)  # limited query
            if handle:
                try:
                    size = w.DWORD(32768)
                    path = c.create_unicode_buffer(size.value)
                    if image(handle, 0, path, c.byref(size)):
                        names.add(ntpath.basename(path.value).lower())
                finally:
                    close(handle)
        return True

    _api(user, "EnumWindows", w.BOOL, callback, w.LPARAM)(collect, 0)
    return sorted(names)


class IconData(c.Structure):
    _fields_ = [
        ("size", w.DWORD), ("hwnd", w.HWND), ("uid", w.UINT), ("flags", w.UINT),
        ("message", w.UINT), ("icon", w.HICON), ("tip", w.WCHAR * 128),
        ("state", w.DWORD), ("mask", w.DWORD), ("info", w.WCHAR * 256),
        ("timeout", w.UINT), ("title", w.WCHAR * 64), ("info_flags", w.DWORD),
        ("guid", c.c_byte * 16), ("balloon", w.HICON),
    ]


class WindowsShell:
    """Own a hidden notification window on the Tcl message thread.

    Only enqueue actions in WndProc. Never manipulate Tk inside a native callback.
    """
    MESSAGE = 0x8000 + 33
    KEY = 0x513
    TALK = 0x514

    def __init__(self, events, root_id, *, interactive=True):
        self.events = events
        self.hwnd = self.badge = None
        self.talk = False
        self.tray = self.hotkey = False
        if sys.platform != "win32" or c.sizeof(c.c_void_p) != 8:
            return
        u = c.WinDLL("user32", use_last_error=True)
        proc = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        self._replace = _api(u, "SetWindowLongPtrW", c.c_void_p, w.HWND, c.c_int, c.c_void_p)
        self._call = _api(u, "CallWindowProcW", c.c_ssize_t, c.c_void_p, w.HWND,
                          w.UINT, w.WPARAM, w.LPARAM)
        self._destroy = _api(u, "DestroyWindow", w.BOOL, w.HWND)
        self._unregister = _api(u, "UnregisterHotKey", w.BOOL, w.HWND, c.c_int)
        self._notify = _api(c.WinDLL("shell32"), "Shell_NotifyIconW", w.BOOL,
                            w.DWORD, c.POINTER(IconData))
        self._restart = _api(u, "RegisterWindowMessageW", w.UINT, w.LPCWSTR)("TaskbarCreated")
        send = _api(u, "SendMessageW", c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        frame = _api(u, "GetAncestor", w.HWND, w.HWND, w.UINT)(root_id, 2)
        icon = send(frame, 0x007F, 0, 0) or send(frame, 0x007F, 1, 0)  # WM_GETICON
        if not icon:
            icon = _api(u, "LoadIconW", w.HICON, w.HINSTANCE, c.c_void_p)(None, 32512)
        create = _api(u, "CreateWindowExW", w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
                      c.c_int, c.c_int, c.c_int, c.c_int, w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p)
        self._create = create
        self._user = u
        self._interactive = interactive
        self._callback = proc(self._dispatch)
        self.hwnd = create(0, "STATIC", "LINN Assistant", 0, 0, 0, 0, 0, None, None, None, None)
        if not self.hwnd:
            return
        self._old = self._replace(self.hwnd, -4, self._callback)
        if not self._old:
            self._destroy(self.hwnd)
            self.hwnd = None
            return
        self._data = IconData(c.sizeof(IconData), self.hwnd, 1, 7, self.MESSAGE, icon,
                              "LINN AI Assistant · Open command window")
        if interactive:
            self.tray = bool(self._notify(0, c.byref(self._data)))
            register = _api(u, "RegisterHotKey", w.BOOL, w.HWND, c.c_int, w.UINT, w.UINT)
            self.hotkey = bool(register(self.hwnd, self.KEY, 0x4003, 0x20))  # no-repeat Ctrl Alt Space

    def arm(self):
        if not self.hwnd or not self._interactive:
            return False
        if not self.talk:
            register = _api(self._user, "RegisterHotKey", w.BOOL, w.HWND, c.c_int, w.UINT, w.UINT)
            self.talk = bool(register(self.hwnd, self.TALK, 0x4000, 0x77))
        return self.talk

    def disarm(self):
        if self.talk:
            self._unregister(self.hwnd, self.TALK)
            self.talk = False

    def notice(self, text):
        """Small non-activating status banner. Never take focus from the target."""
        if not self.hwnd:
            return False
        if not self.badge:
            width = _api(self._user, "GetSystemMetrics", c.c_int, c.c_int)(0)
            # NOACTIVATE | TOOLWINDOW | TOPMOST, popup, centered label.
            self.badge = self._create(0x08000088, "STATIC", "", 0x80800201,
                                      max(0, (width-510)//2), 12, 510, 50, None, None, None, None)
        if not self.badge:
            return False
        if text:
            _api(self._user, "SetWindowTextW", w.BOOL, w.HWND, w.LPCWSTR)(self.badge, text)
        _api(self._user, "ShowWindow", w.BOOL, w.HWND, c.c_int)(self.badge, 4 if text else 0)
        return True

    def _dispatch(self, hwnd, msg, wp, lp):
        if msg == 0x0312 and wp == self.TALK:
            if self.talk:
                self.events.put(("talk_down", None))
            return 0
        if msg == 0x0312 and wp == self.KEY:  # WM_HOTKEY
            self.events.put(("shell", "show"))
            return 0
        if msg == self.MESSAGE:
            if wp == 1 and lp in (0x202, 0x205):  # left / right release
                self.events.put(("shell", "show" if lp == 0x202 else "menu"))
            return 0
        if self._restart and msg == self._restart and self._interactive:
            self.tray = bool(self._notify(0, c.byref(self._data)))
            self.events.put(("shell", "refresh" if self.tray else "show"))
            return 0
        return self._call(self._old, hwnd, msg, wp, lp)

    def close(self):
        if self.hwnd:
            self.disarm()
            if self.badge:
                self._destroy(self.badge)
                self.badge = None
            if self.hotkey:
                self._unregister(self.hwnd, self.KEY)
            if self.tray:
                self._notify(2, c.byref(self._data))
            self._replace(self.hwnd, -4, self._old)
            self._destroy(self.hwnd)
            self.hwnd = None
            self.tray = self.hotkey = False
