"""Create the Desk Terminal shortcuts on the Desktop and in the Start menu."""
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent.parent
ICON = r"windows\desk-blue.ico"  # a new file name makes Windows drop the old picture from its icon cache
APP_MARK = "taskbar"  # raise when every shortcut has to be visited again
create = r"""
$shell = New-Object -ComObject WScript.Shell
foreach ($place in 'Desktop', 'Programs') {
  $link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath($place)) 'Desk Terminal.lnk'))
  $link.TargetPath = $env:DESK_PROGRAM
  $link.Arguments = '"' + (Join-Path $env:DESK_FOLDER 'app.py') + '"'
  $link.WorkingDirectory = $env:DESK_FOLDER
  $link.IconLocation = (Join-Path $env:DESK_FOLDER $env:DESK_ICON) + ',0'
  $link.Description = 'Desk Terminal'
  $link.Save()
}
"""
# Lists every shortcut that opens this folder. Its icon changes only if it still shows the first one: a picture chosen by hand stays.
repoint = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$shell = New-Object -ComObject WScript.Shell
$app = Join-Path $env:DESK_FOLDER 'app.py'
$old = Join-Path $env:DESK_FOLDER 'desk.ico'
$places = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'),
  (Join-Path $env:APPDATA 'Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar')) | Where-Object { $_ -and (Test-Path $_) }
foreach ($file in Get-ChildItem -Path $places -Filter *.lnk) {
  $link = $shell.CreateShortcut($file.FullName)
  if ($link.Arguments.Trim('"') -ne $app) { continue }
  if ($link.IconLocation.Split(',')[0] -eq $old) {
    $link.IconLocation = (Join-Path $env:DESK_FOLDER $env:DESK_ICON) + ',0'
    $link.Save()
  }
  $file.FullName
}
"""


def run(script, **extra):
    """The lines the script writes."""
    powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    result = subprocess.run([str(powershell), "-NoProfile", "-Command", script], check=True, timeout=60,
                            capture_output=True, encoding="utf-8", errors="replace",
                            creationflags=0x08000000,  # no console window
                            env={**os.environ, "DESK_FOLDER": str(here), "DESK_ICON": ICON, **extra})
    return result.stdout.splitlines()


def update_shortcuts():
    """Current icon and the window's identity, for every shortcut that opens this folder."""
    sys.path.insert(0, str(here))  # also when this file is started by INSTALL APP.bat
    from windows import taskbar
    for shortcut in run(repoint):
        if shortcut.strip():
            taskbar.stamp(shortcut.strip())


def refresh(base):
    """Bring shortcuts made by an earlier version up to date. Done once per folder."""
    done = base / "icon.txt"
    mark = f"{here / ICON} {APP_MARK}"
    if done.exists() and done.read_text(encoding="utf-8") == mark:
        return
    update_shortcuts()
    done.write_text(mark, encoding="utf-8")


def main():
    program = Path(sys.base_prefix) / "pythonw.exe"
    if not program.exists():
        sys.exit(f"{program} is missing")
    run(create, DESK_PROGRAM=str(program))
    try:
        update_shortcuts()
    except Exception as e:  # the shortcuts work anyway, and the program tries again when it starts
        print(f"Taskbar identity not set: {e}")
    print("Shortcuts created.")


if __name__ == "__main__":
    main()
