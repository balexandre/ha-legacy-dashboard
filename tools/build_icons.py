#!/usr/bin/env python3
"""Rebuild legacy_dashboard/app/mdi.json from the @mdi/js package.

Usage:
  curl -sL https://cdn.jsdelivr.net/npm/@mdi/js@7.4.47/mdi.js -o /tmp/mdi.js
  python3 tools/build_icons.py /tmp/mdi.js
"""
import json
import re
import sys
from pathlib import Path

src = Path(sys.argv[1]).read_text()
icons = {}
for name, path in re.findall(r'export var mdi(\w+) = "([^"]+)"', src):
    # mdiTrashCanOutline -> trash-can-outline, mdiNumeric10Box -> numeric-10-box
    kebab = re.sub(r"(?<!^)(?=[A-Z])|(?<=[a-zA-Z])(?=[0-9])", "-", name).lower()
    icons[kebab] = path
out = Path(__file__).resolve().parent.parent / "legacy_dashboard" / "app" / "mdi.json"
out.write_text(json.dumps(icons, separators=(",", ":")))
print("wrote %d icons to %s" % (len(icons), out))
