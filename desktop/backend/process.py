"""One Windows job per child. Terminate only processes started by this service."""

import ctypes as c
import subprocess
import threading
from ctypes import wintypes as w

kernel = c.WinDLL("kernel32", use_last_error=True)
kernel.CreateJobObjectW.restype = w.HANDLE
kernel.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
kernel.CloseHandle.argtypes = [w.HANDLE]


class Limits(c.Structure):
    _fields_ = [
        ("process", c.c_longlong),
        ("job", c.c_longlong),
        ("flags", w.DWORD),
        ("min", c.c_size_t),
        ("max", c.c_size_t),
        ("active", w.DWORD),
        ("aff", c.c_size_t),
        ("priority", w.DWORD),
        ("scheduling", w.DWORD),
    ]


class Extended(c.Structure):
    _fields_ = [("basic", Limits), ("io", c.c_ulonglong * 6), ("mem", c.c_size_t * 4)]


class Child:
    def __init__(self, command, cwd, stdin=subprocess.PIPE):
        self.job = kernel.CreateJobObjectW(None, None)
        ext = Extended()
        ext.basic.flags = 0x2000
        if not self.job or not kernel.SetInformationJobObject(
            self.job, 9, c.byref(ext), c.sizeof(ext)
        ):
            raise c.WinError(c.get_last_error())
        try:
            self.p = subprocess.Popen(
                command,
                cwd=cwd,
                stdin=stdin,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
                encoding="utf8",
                errors="replace",
                bufsize=1,
            )
            if not kernel.AssignProcessToJobObject(self.job, int(self.p._handle)):
                self.p.kill()
                raise c.WinError(c.get_last_error())
        except Exception:
            kernel.CloseHandle(self.job)
            raise
        self.lock = threading.Lock()

    def close(self):
        with self.lock:
            if self.job:
                kernel.CloseHandle(self.job)
                self.job = None
                try:
                    self.p.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    self.p.kill()
                    self.p.wait(timeout=3)
                if self.p.stdin:
                    self.p.stdin.close()
                self.p.stdout.close()
