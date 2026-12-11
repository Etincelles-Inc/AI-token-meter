"""Recognize this executable's own MSIX identity, not an inherited host identity."""
import ctypes
import os
import sys
from functools import lru_cache
from pathlib import Path

@lru_cache(maxsize=1)
def package_family():
    if os.name != "nt":
        return None
    try:
        api = ctypes.WinDLL("kernel32")
        length = ctypes.c_uint32()
        full_name = api.GetCurrentPackageFullName
        full_name.argtypes = [ctypes.POINTER(ctypes.c_uint32), ctypes.c_wchar_p]
        full_name.restype = ctypes.c_long
        if full_name(ctypes.byref(length), None) != 122:
            return None
        name = ctypes.create_unicode_buffer(length.value)
        if full_name(ctypes.byref(length), name):
            return None
        size = ctypes.c_uint32()
        path_api = api.GetPackagePathByFullName
        path_api.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32), ctypes.c_wchar_p]
        path_api.restype = ctypes.c_long
        if path_api(name.value, ctypes.byref(size), None) != 122:
            return None
        path = ctypes.create_unicode_buffer(size.value)
        if path_api(name.value, ctypes.byref(size), path):
            return None
        if not Path(sys.executable).resolve().is_relative_to(Path(path.value).resolve()):
            return None
        length = ctypes.c_uint32()
        family_api = api.GetCurrentPackageFamilyName
        family_api.argtypes = [ctypes.POINTER(ctypes.c_uint32), ctypes.c_wchar_p]
        family_api.restype = ctypes.c_long
        if family_api(ctypes.byref(length), None) != 122:
            return None
        family = ctypes.create_unicode_buffer(length.value)
        return family.value if family_api(ctypes.byref(length), family) == 0 else None
    except (OSError, AttributeError, ValueError):
        return None

def has_msix_marker():
    return bool(getattr(sys,"frozen",False) and (Path(sys.executable).parent/"msix-native-only.json").exists())

def is_store_install():
    # A copied/unregistered package payload must never fall back to external edits.
    return package_family() is not None or has_msix_marker()
