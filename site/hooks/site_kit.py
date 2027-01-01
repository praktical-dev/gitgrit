"""MkDocs hook: ship @praktical/site-kit (cookie banner, accessibility menu)
from our own host.

Visitors must not fetch it from a CDN: that would hand their IP address to a
third party before they chose anything. So the build writes the kit's single
file to assets/site-kit.js, at exactly the version site/package-lock.json
pins (Dependabot raises it):

- after `npm ci` in site/, from node_modules, when its version matches;
- otherwise from the tarball the lockfile names, checked against its
  sha512 integrity and cached in site/.cache/site-kit/.

`config.extra.site_kit_src` is the file's URL with ?v=<content hash>, so a
deploy never pairs new HTML with a cached old kit (see cache_bust.py).
"""

import base64
import hashlib
import io
import json
import tarfile
import urllib.request
from pathlib import Path

PACKAGE = "@praktical/site-kit"
MEMBER = "package/dist/site-kit.js"
TARGET = "assets/site-kit.js"

_kit: bytes = b""


def on_config(config):
    global _kit
    site = Path(config["config_file_path"]).parent
    _kit = _read(site)
    config["extra"]["site_kit_src"] = f"{TARGET}?v={hashlib.sha256(_kit).hexdigest()[:10]}"
    return config


def on_post_build(config):
    target = Path(config["site_dir"]) / TARGET
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(_kit)


def _read(site: Path) -> bytes:
    pinned = json.loads((site / "package-lock.json").read_text())["packages"][f"node_modules/{PACKAGE}"]
    installed = site / "node_modules" / PACKAGE
    manifest = installed / "package.json"
    if manifest.is_file() and json.loads(manifest.read_text()).get("version") == pinned["version"]:
        return (installed / "dist" / "site-kit.js").read_bytes()
    cached = site / ".cache" / "site-kit" / f"site-kit-{pinned['version']}.js"
    if cached.is_file():
        return cached.read_bytes()
    with urllib.request.urlopen(pinned["resolved"], timeout=30) as answer:
        tarball = answer.read()
    algorithm, expected = pinned["integrity"].split("-", 1)
    if base64.b64encode(hashlib.new(algorithm, tarball).digest()).decode() != expected:
        raise RuntimeError(f"{PACKAGE} {pinned['version']}: the tarball doesn't match package-lock.json's integrity")
    with tarfile.open(fileobj=io.BytesIO(tarball), mode="r:gz") as archive:
        kit = archive.extractfile(MEMBER).read()
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(kit)
    return kit
