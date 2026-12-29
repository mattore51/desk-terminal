"""Tell Windows that the window and the shortcuts belong to Desk Terminal, not to Python.

The program runs on pythonw.exe, so without this a pinned window shows Python's picture and name
and opens nothing. Three things are needed: the process takes an identity of its own, the window says
how to start it again, and the shortcuts carry the same identity so that Windows shows one icon.
"""
import ctypes
import os
import sys
import uuid
from ctypes import wintypes
from pathlib import Path

APP_ID = "DeskTerminal.App"
NAME = "Desk Terminal"
HERE = Path(__file__).resolve().parent.parent
ICON = HERE / "windows" / "desk-blue.ico"


class Guid(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_ubyte * 16)]

    def __init__(self, text):
        super().__init__()
        self.bytes[:] = uuid.UUID(text).bytes_le


class Key(ctypes.Structure):
    _fields_ = [("format", Guid), ("number", wintypes.DWORD)]


class Value(ctypes.Structure):  # PROPVARIANT, only ever holding a text
    _fields_ = [("type", ctypes.c_ushort), ("reserved", ctypes.c_ushort * 3), ("text", ctypes.c_wchar_p), ("rest", ctypes.c_void_p)]


def key(number):
    return Key(Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), number)


RELAUNCH_COMMAND, RELAUNCH_ICON, RELAUNCH_NAME, ID = key(2), key(3), key(4), key(5)
PROPERTY_STORE = "886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"


def call(pointer, index, *args):
    """Call a method of a Windows COM object by its position in the table."""
    table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    kinds = [type(a) if not hasattr(a, "_obj") else ctypes.c_void_p for a in args]
    method = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *kinds)(table[index])
    return method(pointer, *args)


def release(pointer):
    table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(table[2])(pointer)


def write(store, values):
    for name, text in values:
        value = Value(31, (ctypes.c_ushort * 3)(), text, None)  # 31: VT_LPWSTR
        call(store, 6, ctypes.byref(name), ctypes.byref(value))  # SetValue
    call(store, 7)  # Commit


def identify():
    """Before the window opens."""
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(APP_ID))


def own_window():
    """This program's window. A search by title alone could find the folder of the same name."""
    user32, found = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):
        process = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(process))
        title = ctypes.create_unicode_buffer(64)
        user32.GetWindowTextW(window, title, 64)
        if process.value == os.getpid() and title.value == NAME:
            found.append(window)
        return not found

    user32.EnumWindows(look, 0)
    return found[0] if found else None


def relaunch(window):
    """What the pinned icon of this window shows and starts."""
    ctypes.windll.ole32.CoInitialize(None)
    program = Path(sys.base_prefix) / "pythonw.exe"
    store = ctypes.c_void_p()
    get = ctypes.windll.shell32.SHGetPropertyStoreForWindow
    get.argtypes, get.restype = [wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p], ctypes.HRESULT
    get(window, ctypes.byref(Guid(PROPERTY_STORE)), ctypes.byref(store))
    try:
        # The identity goes last: Windows reads the other three when it is set.
        write(store, [(RELAUNCH_COMMAND, f'"{program}" "{HERE / "app.py"}"'), (RELAUNCH_NAME, NAME),
                      (RELAUNCH_ICON, f"{ICON},0"), (ID, APP_ID)])
    finally:
        release(store)


def stamp(shortcut):
    """Give a shortcut the same identity as the window."""
    ole32 = ctypes.windll.ole32
    ole32.CoInitialize(None)
    link, file, store = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    ole32.CoCreateInstance.restype = ctypes.HRESULT
    ole32.CoCreateInstance(ctypes.byref(Guid("00021401-0000-0000-C000-000000000046")), None, 1,  # ShellLink
                           ctypes.byref(Guid("000214F9-0000-0000-C000-000000000046")), ctypes.byref(link))
    try:
        call(link, 0, ctypes.byref(Guid("0000010B-0000-0000-C000-000000000046")), ctypes.byref(file))  # IPersistFile
        call(file, 5, ctypes.c_wchar_p(str(shortcut)), wintypes.DWORD(2))  # Load for writing
        call(link, 0, ctypes.byref(Guid(PROPERTY_STORE)), ctypes.byref(store))
        write(store, [(ID, APP_ID)])
        call(file, 6, ctypes.c_wchar_p(str(shortcut)), wintypes.BOOL(True))  # Save
    finally:
        for pointer in (store, file, link):
            if pointer:
                release(pointer)
