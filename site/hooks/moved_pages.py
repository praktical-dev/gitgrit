"""Pages that moved: the old address keeps working, and Google indexes only the new one.

Each old address gets a small page that sends the visitor on at once and names
the new address as canonical. It isn't a docs page, so it is in neither the
nav nor sitemap.xml. A meta refresh of 0 is what Google treats as a permanent
redirect on a static host, where we can't answer 301.

Add a move to MOVED: old path -> new path, both as served.
"""

from html import escape
from pathlib import Path

MOVED = {
    "features/analytics/": "features/dashboard/",
}

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Moved</title>
<link rel="canonical" href="{to}">
<meta http-equiv="refresh" content="0; url={to}">
</head>
<body><p>This page moved to <a href="{to}">{to}</a>.</p></body>
</html>
"""


def on_post_build(config):
    site = config.site_url.rstrip("/") + "/"
    for old, new in MOVED.items():
        page = Path(config.site_dir) / old / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(_PAGE.format(to=escape(site + new)), encoding="utf-8")
