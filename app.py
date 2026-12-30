"""Desk Terminal as a desktop app: one window, one taskbar icon, no console."""
import html
import json
import os
import site
import sys
import threading
import time
import traceback
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DeskTerminal"
BASE.mkdir(parents=True, exist_ok=True)
if sys.platform == "win32":
    # The shortcut starts the plain Python program, so that Windows shows a single icon.
    site.addsitedir(str(BASE / "env" / "Lib" / "site-packages"))
    os.environ.setdefault("DESK_DATA", str(BASE / "data"))
log = open(BASE / "app.log", "w", encoding="utf-8", buffering=1)
sys.stdout = sys.stderr = log
sys.path.insert(0, str(HERE))
os.chdir(HERE)
os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--lang=en-GB")  # dialogs and dates in English too
import updater

TITLE = "Desk Terminal"
PORT = int(os.environ.get("DESK_PORT", "8765"))
PAGE = """<!doctype html><meta charset="utf-8"><title>Desk Terminal</title><style>
body{margin:0;height:100vh;display:grid;place-content:center;background:#0a0a0b;color:#e9e6df;font:18px "Segoe UI",sans-serif}
h1{font-size:34px;margin:0 0 8px;color:#ffa028}p{margin:0;max-width:60ch;color:#9c988f}</style><h1>Desk Terminal</h1><p>%s</p>"""


def greeting_words():
    try:
        data = Path(os.environ.get("DESK_DATA", HERE / "data"))
        greeting, name = json.loads((data / "welcome.json").read_text(encoding="utf-8"))
        if isinstance(greeting, str) and isinstance(name, str):
            return greeting.strip()[:48] or "Welcome", name.strip()[:32] or "Trader"
    except (OSError, ValueError, TypeError):
        pass
    return "Welcome", "Trader"


def welcome_page():
    # The window opens before DuckDB is available.
    page = (HERE / "static" / "welcome.html").read_text(encoding="utf-8")
    title, person = map(html.escape, greeting_words())
    return page.replace("Welcome <strong>Trader</strong>", f"{title} <strong>{person}</strong>")


def terminal_address():
    """The terminal, asking it to open the welcome screen like a curtain (static/intro.js)."""
    greeting, name = greeting_words()
    return f"http://127.0.0.1:{PORT}/?{urlencode({'intro': 1, 'greeting': greeting, 'name': name})}"


def listening():
    import socket
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def flash_on_alert(server):
    """Make the taskbar icon blink when an alert rings."""
    import ctypes

    class Info(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("window", ctypes.c_void_p), ("flags", ctypes.c_uint), ("count", ctypes.c_uint), ("timeout", ctypes.c_uint)]
    user32 = ctypes.windll.user32
    user32.FindWindowW.restype = ctypes.c_void_p
    known = set()
    while True:
        time.sleep(1)
        new = {a["id"] for a in list(server.RINGING)} - known
        if new:
            known |= new
            window = user32.FindWindowW(None, TITLE)
            if window:
                info = Info(ctypes.sizeof(Info), window, 3 | 12, 0, 0)  # blink until the window is opened
                user32.FlashWindowEx(ctypes.byref(info))


def restart():
    """Open the program again with the new files, then close this copy."""
    import subprocess
    subprocess.Popen([sys.executable, str(HERE / "app.py")], cwd=HERE, env={**os.environ, "DESK_RESTART": "1"}, close_fds=True)
    os._exit(0)


def new_icon():
    try:
        from windows import make_shortcut
        make_shortcut.refresh(BASE)
    except Exception:  # the shortcuts stay as they were: nothing else depends on them
        traceback.print_exc()


def taskbar_identity():
    """Make a pinned window show Desk Terminal and open it, not Python."""
    try:
        from windows import taskbar
        for _ in range(100):
            if window := taskbar.own_window():
                return taskbar.relaunch(window)
            time.sleep(0.1)
        print("[taskbar] window not found", flush=True)
    except Exception:
        traceback.print_exc()


def boot(window):
    if sys.platform == "win32":
        threading.Thread(target=taskbar_identity, daemon=True).start()
    try:
        if not listening():
            import server
            threading.Thread(target=server.serve, daemon=True).start()
            for _ in range(240):
                if listening():
                    break
                time.sleep(0.25)
            else:
                raise RuntimeError("the terminal did not start in one minute")
            server.RESTART = restart
            updater.started()
            if sys.platform == "win32":
                threading.Thread(target=flash_on_alert, args=(server,), daemon=True).start()
                threading.Thread(target=new_icon, daemon=True).start()
        if sys.platform == "win32" and (BASE / "data" / "phone.json").exists():
            import ctypes
            # Keep the computer awake (the screen may still turn off) so that the phone can reach it.
            keep = lambda: ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
            threading.Thread(target=lambda: (keep(), threading.Event().wait()), daemon=True).start()
        window.load_url(terminal_address())
    except Exception:
        traceback.print_exc()
        if updater.rollback():  # the new version does not work: go back to the previous one
            return restart()
        window.load_html(PAGE % f"It could not start. Close this window and try again. If it happens again, send Claude the file {BASE / 'app.log'}")


def main():
    if os.environ.pop("DESK_RESTART", None):  # wait until the copy that is closing lets go
        for _ in range(60):
            if not listening():
                break
            time.sleep(0.25)
        time.sleep(1)
    if not listening() and updater.at_start():
        return restart()
    if sys.platform == "win32":
        try:
            from windows import taskbar
            taskbar.identify()
        except Exception:
            traceback.print_exc()
    import webview
    webview.settings["ALLOW_DOWNLOADS"] = True  # lets the window save the exported portfolio
    window = webview.create_window(TITLE, html=welcome_page(), width=1600, height=950,
                                   min_size=(900, 600), maximized=True, background_color="#000000", text_select=True)
    webview.start(boot, window, private_mode=False, storage_path=str(BASE / "window"), icon=str(HERE / "windows" / "desk-blue.ico"))
    os._exit(0)  # closing the window stops everything


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, f"Desk Terminal could not open its window.\nUse START.bat for now, and send Claude the file\n{BASE / 'app.log'}", TITLE, 16)
