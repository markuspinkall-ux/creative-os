"""Speicher wirklich an das System zurückgeben.

Python und Qt geben freigewordenen Speicher oft nicht sofort zurück: die glibc behält ihn für
später. Nach dem Freigeben großer Dinge (Spracherkennung, Menüs) räumt freigeben() auf, damit der
Verbrauch im Taskmanager auch tatsächlich sinkt.
"""
import ctypes
import gc

try:
    _libc = ctypes.CDLL("libc.so.6")
    _trim = _libc.malloc_trim
    _trim.argtypes = [ctypes.c_size_t]
    _trim.restype = ctypes.c_int
except (OSError, AttributeError):  # keine glibc
    _trim = None


def freigeben():
    """Müll einsammeln und freien Speicher an das System zurückgeben. → True, wenn malloc_trim lief."""
    gc.collect()
    if _trim is None:
        return False
    try:
        _trim(0)
        return True
    except OSError:
        return False
