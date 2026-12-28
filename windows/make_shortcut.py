"""Create the Desk Terminal shortcuts on the Desktop and in the Start menu."""
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent.parent
ICON = r"windows\desk-blue.ico"  # a new file name makes Windows drop the old picture from its icon cache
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
# Only shortcuts that open this folder and still show the first icon are changed: a picture chosen by hand stays.
repoint = r"""
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
$app = Join-Path $env:DESK_FOLDER 'app.py'
$old = Join-Path $env:DESK_FOLDER 'desk.ico'
$places = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'),
  (Join-Path $env:APPDATA 'Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar')) | Where-Object { $_ -and (Test-Path $_) }
foreach ($file in Get-ChildItem -Path $places -Filter *.lnk) {
  $link = $shell.CreateShortcut($file.FullName)
  if ($link.Arguments.Trim('"') -eq $app -and $link.IconLocation.Split(',')[0] -eq $old) {
    $link.IconLocation = (Join-Path $env:DESK_FOLDER $env:DESK_ICON) + ',0'
    $link.Save()
  }
}
"""


def run(script, **extra):
    powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    subprocess.run([str(powershell), "-NoProfile", "-Command", script], check=True, timeout=60,
                   creationflags=0x08000000,  # no console window
                   env={**os.environ, "DESK_FOLDER": str(here), "DESK_ICON": ICON, **extra})


def refresh_icon(base):
    """Give shortcuts made by an earlier version the current icon. Done once per folder."""
    done = base / "icon.txt"
    mark = str(here / ICON)
    if done.exists() and done.read_text(encoding="utf-8") == mark:
        return
    run(repoint)
    done.write_text(mark, encoding="utf-8")


def main():
    program = Path(sys.base_prefix) / "pythonw.exe"
    if not program.exists():
        sys.exit(f"{program} is missing")
    run(create, DESK_PROGRAM=str(program))
    print("Shortcuts created.")


if __name__ == "__main__":
    main()
