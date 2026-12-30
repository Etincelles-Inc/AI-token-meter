"""Read-only Microsoft Store checks for this product's registered Windows package."""
import ctypes
import os
from pathlib import Path
import sys
import time

from .package_identity import package_family

STORE_FAMILY = "EtincellesInc.EtincellesTokenMeter_3fvk8m44qmwp2"
PRODUCT_ID = "9NPH99L94WFN"
CHECK_INTERVAL = 6 * 60 * 60
CHECK_TIMEOUT = 30
PENDING = 2


def is_store_product():
    # A marker, a preview or an unrelated host package is insufficient.
    return package_family() == STORE_FAMILY


def open_listing():
    try:
        os.startfile("ms-windows-store://pdp/?ProductId=" + PRODUCT_ID)
    except OSError:
        os.startfile("https://apps.microsoft.com/detail/" + PRODUCT_ID)


class StoreQuery:
    def __init__(self, hwnd):
        if not is_store_product() or not hwnd:
            raise OSError("No Store window")
        # The MSIX ships the component beside the executable, outside PyInstaller's
        # temporary directory. Never search PATH or a user configuration directory.
        dll = ctypes.WinDLL(str(Path(sys.executable).resolve().with_name("StoreUpdates.dll")))
        dll.BeginUpdateCheck.argtypes = [ctypes.c_void_p]
        dll.BeginUpdateCheck.restype = ctypes.c_void_p
        dll.PollUpdateCheck.argtypes = [ctypes.c_void_p]
        dll.PollUpdateCheck.restype = ctypes.c_int
        dll.EndUpdateCheck.argtypes = [ctypes.c_void_p]
        dll.EndUpdateCheck.restype = None
        self.dll = dll
        self.handle = dll.BeginUpdateCheck(hwnd)
        if not self.handle:
            raise OSError("Microsoft Store check unavailable")

    def poll(self):
        return self.dll.PollUpdateCheck(self.handle)

    def close(self):
        if self.handle:
            handle, self.handle = self.handle, None
            self.dll.EndUpdateCheck(handle)


class UpdateTracker:
    """Start and poll on the HWND's thread. Never wait for the Store in Tk."""
    def __init__(self, window, report):
        self.window = window
        self.report = report
        self.query = None
        self.manual = False
        self.due = time.monotonic() + 5

    def check_now(self):
        self.manual = True
        self.due = 0

    def tick(self):
        now = time.monotonic()
        if self.query is None and now < self.due:
            return
        result = None
        try:
            if self.query is None:
                self.query = StoreQuery(self.window())
                self.deadline = now + CHECK_TIMEOUT
            status = self.query.poll()
            if status == PENDING and now < self.deadline:
                return
            if status in (0, 1):
                result = bool(status)
        except (OSError, AttributeError, ctypes.ArgumentError):
            # A disabled Store or a missing Windows API must leave monitoring usable.
            pass
        manual, self.manual = self.manual, False
        self.close()
        self.due = now + CHECK_INTERVAL
        self.report(result, manual)

    def close(self):
        if self.query is not None:
            query, self.query = self.query, None
            query.close()
