"""Keeps Desk Terminal up to date from its GitHub repository.

A new version is downloaded, checked and swapped in before the program starts.
The previous files are kept, and come back by themselves if the new version does not start.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DeskTerminal"
REPO = "mattore51/desk-terminal"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/main/VERSION"
ZIP_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/main"
STATE, BACKUP = BASE / "update.json", BASE / "previous"
NEEDED = {"app.py", "dividends.py", "english.py", "server.py", "updater.py", "volatility.py", "VERSION", "requirements.txt", "app-requirements.txt", "static/index.html", "static/app.js", "static/style.css"}
PRIVATE = {"seed.json"}  # personal files are never touched by an update


def read(url, limit, timeout):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Desk Terminal"}), timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("the download is larger than expected")
    return data


def current():
    try:
        return (HERE / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


def number(v):
    if not re.fullmatch(r"\d+\.\d+\.\d+", v):
        raise ValueError("not a version number")
    return tuple(map(int, v.split(".")))


def state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(**new):
    STATE.write_text(json.dumps({**state(), **new}), encoding="utf-8")


def available(timeout=4):
    """The newer version on GitHub, or None."""
    v = read(VERSION_URL, 100, timeout).decode().strip()
    return v if number(v) > number(current()) and v != state().get("bad") else None


def unpack(blob):
    files = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if sum(i.file_size for i in z.infolist()) > 40_000_000:
            raise ValueError("the update is larger than expected")
        for i in z.infolist():
            name = i.filename.partition("/")[2]
            if i.is_dir() or not name or name in PRIVATE or name.startswith("."):
                continue
            if ".." in name.split("/") or "\\" in name or ":" in name or name.startswith("/"):
                raise ValueError("unsafe file name in the update")
            files[name] = z.read(i)
    if missing := NEEDED - set(files):
        raise ValueError(f"the update is incomplete: {sorted(missing)}")
    for name, data in files.items():
        if name.endswith(".py"):
            compile(data, name, "exec")
    return files


def libraries():
    """Install the exact, hash-checked libraries when their list changed."""
    uv, python = BASE / "uv.exe", BASE / "env" / "Scripts" / "python.exe"
    if not uv.exists() or not python.exists():
        return
    env = {**os.environ, "UV_NO_CACHE": "1", "UV_PYTHON_INSTALL_DIR": str(BASE / "python")}
    for name, extra in (("requirements.txt", []), ("app-requirements.txt", ["--no-deps"])):
        subprocess.run([str(uv), "pip", "install", "--python", str(python), *extra, "--require-hashes", "--only-binary", ":all:", "-r", str(HERE / name)],
                       check=True, env=env, creationflags=0x08000000 if sys.platform == "win32" else 0, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.copyfile(HERE / "requirements.txt", BASE / "installed.txt")


def install(version):
    files = unpack(read(ZIP_URL, 30_000_000, 60))
    if files["VERSION"].decode().strip() != version:
        raise ValueError("the update changed while downloading")
    changed = {n: d for n, d in files.items() if not (HERE / n).exists() or (HERE / n).read_bytes() != d}
    shutil.rmtree(BACKUP, ignore_errors=True)
    for name in changed:
        if (HERE / name).exists():
            (BACKUP / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE / name, BACKUP / name)
    save(pending=version, tried=False, old=current(), added=[n for n in changed if not (HERE / n).exists()])
    try:
        for name, data in changed.items():
            (HERE / name).parent.mkdir(parents=True, exist_ok=True)
            (HERE / name).write_bytes(data)
        if {"requirements.txt", "app-requirements.txt"} & set(changed):
            libraries()
    except Exception:
        rollback()
        raise


def rollback():
    """Put the previous files back and never try the same version again."""
    s = state()
    if not s.get("pending"):
        return False
    lists = False
    for f in BACKUP.rglob("*"):
        if f.is_file():
            name = f.relative_to(BACKUP)
            shutil.copyfile(f, HERE / name)
            lists |= name.name.endswith("requirements.txt")
    for name in s.get("added", []):
        (HERE / name).unlink(missing_ok=True)
    save(pending=None, bad=s["pending"], note=f"Version {s['pending']} did not start, so version {s.get('old')} was restored.")
    if lists:
        try:
            libraries()
        except Exception as e:
            print(f"[update] libraries: {type(e).__name__}: {e}", flush=True)
    return True


def started():
    """Called once the program runs: the new version is good."""
    if state().get("pending"):
        save(pending=None, bad=None, note=None)


def at_start():
    """Returns True when new files were installed and the program must start again."""
    s = state()
    if s.get("pending"):
        if s.get("tried"):  # the last start after an update never finished
            return rollback()
        save(tried=True)
        return False
    try:
        v = available()
        if v:
            print(f"[update] installing {v}", flush=True)
            install(v)
            return True
    except Exception as e:  # offline, private repository, or a broken download: keep what works
        print(f"[update] {type(e).__name__}: {e}", flush=True)
    return False
