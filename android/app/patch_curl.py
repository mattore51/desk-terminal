"""Download curl_cffi for Android and let it use the cffi that Android builds have.

Its compiled part works with cffi 1.17.1, but the package asks for 2.0 or newer,
which has no Android build yet. Only that one requirement line changes.
"""
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

VERSION = "0.17.1"
target = Path(sys.argv[1])
if not target.exists():
    with urllib.request.urlopen(f"https://pypi.org/pypi/curl_cffi/{VERSION}/json", timeout=60) as response:
        found = next(f for f in json.load(response)["urls"] if f["filename"] == target.name)
    with urllib.request.urlopen(found["url"], timeout=120) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != found["digests"]["sha256"]:
        sys.exit("curl_cffi download does not match its checksum")
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as old, zipfile.ZipFile(f"{target}.part", "w", zipfile.ZIP_DEFLATED) as new:
        for item in old.infolist():
            body = old.read(item)
            if item.filename.endswith(".dist-info/METADATA"):
                changed = body.replace(b"Requires-Dist: cffi>=2.0.0", b"Requires-Dist: cffi>=1.17").replace(
                    b"Requires-Dist: cffi>=2.1.1", b"Requires-Dist: cffi>=1.17")
                if changed == body:
                    sys.exit("curl_cffi no longer asks for that cffi: check patch_curl.py")
                body = changed
            new.writestr(item, body)
    Path(f"{target}.part").replace(target)
