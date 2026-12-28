"""Connect the phone: publish Desk Terminal inside the user's own Tailscale network."""
import json
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ["DESK_DATA"])
PORT = 8765
sys.path.insert(0, str(next((HERE / "vendor").glob("segno-*.whl"))))


def find_cli():
    places = [Path(os.environ.get(v, "")) / "Tailscale" / "tailscale.exe" for v in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA")]
    return next((str(p) for p in places if p.is_file()), None)


def stop(message):
    print("\n" + message)
    sys.exit(1)


def main():
    cli = os.environ.get("DESK_TAILSCALE") or find_cli()
    if not cli:
        stop("Tailscale was not found on this computer. Install it from https://tailscale.com/download and start this file again.")
    answer = subprocess.run([cli, "status", "--json"], capture_output=True, text=True, encoding="utf-8")
    try:
        status = json.loads(answer.stdout)
    except ValueError:
        stop("Tailscale did not answer. Open Tailscale, check that it is connected, and start this file again.\n" + answer.stderr.strip())
    if status.get("BackendState") != "Running":
        stop("Tailscale is installed but not connected. Open it, sign in, and start this file again.")
    me = status["Self"]
    host = me["DNSName"].rstrip(".").lower()
    login = status.get("User", {}).get(str(me["UserID"]), {}).get("LoginName", "").lower()
    if not host or not login:
        stop("Tailscale did not give a name for this computer. In the Tailscale admin page, under DNS, turn on MagicDNS, then start this file again.")
    print(f"This computer is {host}\nOnly devices signed in as {login} will be allowed.\n")
    print("Turning on the private address. If a link appears below, open it, approve, and come back here.\n", flush=True)
    result = subprocess.run([cli, "serve", "--bg", str(PORT)])
    if result.returncode:
        stop("Tailscale did not turn on the private address. Send Claude a photo of this window.")
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "phone.json").write_text(json.dumps({"host": host, "login": login}), encoding="utf-8")
    url = f"https://{host}/"
    import segno
    code = segno.make(url, error="m").svg_inline(scale=9, border=4, dark="#000", light="#fff")
    page = DATA / "phone.html"
    page.write_text(f"""<!doctype html><meta charset="utf-8"><title>Desk Terminal on your phone</title><style>
body{{background:#0a0a0b;color:#e9e6df;font:18px/1.5 "Segoe UI",sans-serif;max-width:900px;margin:40px auto;padding:0 20px;display:grid;grid-template-columns:auto 1fr;gap:40px;align-items:start}}
h1{{grid-column:1/-1;color:#ffa028;margin:0}}a{{color:#7ab8ff}}li{{margin:0 0 12px}}ol{{padding-left:22px;margin:0}}</style>
<h1>Desk Terminal on your phone</h1><div>{code}</div><ol><li>Open Desk Terminal on this computer and leave it open.</li><li>On the phone, check that Tailscale is connected.</li>
<li>Point the phone camera at the square and open the link.</li><li>Android, in Chrome: menu, then Add to Home screen, then Install.<br>iPhone, in Safari: Share, then Add to Home Screen.</li>
<li>The address is <a href="{url}">{url}</a><br>It works only on your own devices. The first opening can take a minute.</li></ol>""", encoding="utf-8")
    print(f"\nDone. The address for your phone is\n{url}\n\nA page with the code to scan is opening now.")
    if os.environ.get("DESK_NO_BROWSER") != "1":
        webbrowser.open(page.as_uri())


main()
