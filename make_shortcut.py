"""Create the Desk Terminal shortcuts on the Desktop and in the Start menu."""
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
program = Path(sys.base_prefix) / "pythonw.exe"
if not program.exists():
    sys.exit(f"{program} is missing")
script = """
$shell = New-Object -ComObject WScript.Shell
foreach ($place in 'Desktop', 'Programs') {
  $link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath($place)) 'Desk Terminal.lnk'))
  $link.TargetPath = $env:DESK_PROGRAM
  $link.Arguments = '"' + (Join-Path $env:DESK_FOLDER 'app.py') + '"'
  $link.WorkingDirectory = $env:DESK_FOLDER
  $link.IconLocation = (Join-Path $env:DESK_FOLDER 'desk.ico') + ',0'
  $link.Description = 'Desk Terminal'
  $link.Save()
}
"""
powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
subprocess.run([str(powershell), "-NoProfile", "-Command", script], check=True, env={**os.environ, "DESK_PROGRAM": str(program), "DESK_FOLDER": str(here)})
print("Shortcuts created.")
