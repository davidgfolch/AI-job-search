import ctypes
import platform
import time

from commonlib.observability import get_logger

logger = get_logger("commonlib.wake_timer")

if platform.system() == 'Windows':
    from ctypes import wintypes
else:
    wintypes = None

# Windows API constants
CREATE_WAITABLE_TIMER_MANUAL_RESET = 0x00000001
TIMER_ALL_ACCESS = 0x1F0003
INFINITE = 0xFFFFFFFF
WAIT_OBJECT_0 = 0x00000000
WAIT_TIMEOUT = 0x00000102
POLL_SECONDS = 0.5

class WakeableTimer:
    """
    Timer that can wake the Windows system from suspend state.
    Uses CreateWaitableTimer and SetWaitableTimer Windows APIs.
    """
    def __init__(self):
        self.os_type = platform.system()
    
    def wait(self, seconds: int):
        """
        Wait for the specified number of seconds.
        If on Windows, uses a waitable timer that can wake the system.
        On other OS, falls back to time.sleep.
        """
        if platform.system() == 'Windows':
            self._wait_windows(seconds)
        else:
            time.sleep(seconds)

    def _wait_windows(self, seconds: int):  # pragma: no cover - Windows-only path excluded from coverage
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateWaitableTimerW.argtypes = [ctypes.c_void_p, wintypes.BOOL, ctypes.c_wchar_p]
        kernel32.CreateWaitableTimerW.restype = wintypes.HANDLE
        kernel32.SetWaitableTimer.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(wintypes.LARGE_INTEGER), wintypes.LONG,
            ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
        ]
        kernel32.SetWaitableTimer.restype = wintypes.BOOL
        hTimer = kernel32.CreateWaitableTimerW(None, True, None)
        if not hTimer:
            logger.warning("timer.create_failed", error_code=ctypes.GetLastError())
            time.sleep(seconds)
            return
        try:
            duetime = -int(seconds * 10_000_000)
            large_integer = wintypes.LARGE_INTEGER(duetime)
            success = kernel32.SetWaitableTimer(hTimer, ctypes.byref(large_integer), 0, None, None, True)
            if not success:
                logger.warning("timer.set_failed", error_code=ctypes.GetLastError())
                time.sleep(seconds)
                return
            self._wait_until_done(kernel32, hTimer, seconds)
        finally:
            kernel32.CloseHandle(hTimer)

    def _wait_until_done(self, kernel32, hTimer, seconds: int):  # pragma: no cover - Windows-only path
        deadline = time.monotonic() + seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            timeout_ms = min(int(POLL_SECONDS * 1000), max(1, int(remaining * 1000)))
            result = kernel32.WaitForSingleObject(hTimer, timeout_ms)
            if result != WAIT_TIMEOUT:
                if result != WAIT_OBJECT_0:
                    logger.warning("timer.wait_failed", result=result, error_code=ctypes.GetLastError())
                break
