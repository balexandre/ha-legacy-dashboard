#!/usr/bin/env python3
"""Rebuild legacy_dashboard/app/mdi.json (icon name -> SVG path) from MDI.

The names come from @mdi/svg's meta.json: they can't be derived from the
camelCase names in @mdi/js (mdiEvPlugType2 is "ev-plug-type2", but
mdiBattery10 is "battery-10").

Usage:
  curl -sL https://cdn.jsdelivr.net/npm/@mdi/js@7.4.47/mdi.js -o /tmp/mdi.js
  curl -sL https://cdn.jsdelivr.net/npm/@mdi/svg@7.4.47/meta.json -o /tmp/meta.json
  python3 tools/build_icons.py /tmp/mdi.js /tmp/meta.json
"""
import json
import re
import sys
from pathlib import Path

paths = dict(re.findall(r'export var (mdi\w+) = "([^"]+)"', Path(sys.argv[1]).read_text()))
meta = json.loads(Path(sys.argv[2]).read_text())


def camel(name):
    return "mdi" + "".join(part[:1].upper() + part[1:] for part in name.split("-"))


icons = {}
for icon in meta:  # real names first: "power" is also an alias of "exponent"
    path = paths.get(camel(icon["name"]))
    if path:
        icons[icon["name"]] = path
for icon in meta:
    path = paths.get(camel(icon["name"]))
    for name in icon.get("aliases") or []:
        if path and name not in icons:
            icons[name] = path
out = Path(__file__).resolve().parent.parent / "legacy_dashboard" / "app" / "mdi.json"
out.write_text(json.dumps(icons, separators=(",", ":")))
print("wrote %d icons (with aliases) to %s" % (len(icons), out))
