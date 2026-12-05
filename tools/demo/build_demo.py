#!/usr/bin/env python3
"""Build a static demo site from made-up data, with the app's own renderer.

    python3 tools/demo/build_demo.py [output dir, default _site]

Needs the app's dependencies (aiohttp, markdown). Every tab of the demo
dashboard becomes a page; light panels get their own pages. Buttons can't
change anything: in demo mode app.js shows a note instead of posting.
"""
import asyncio
import html
import os
import re
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
APP = ROOT / "legacy_dashboard" / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(HERE))
os.environ.setdefault("TZ", "UTC")

import json  # noqa: E402

import demo_data as D  # noqa: E402
import render  # noqa: E402
import server  # noqa: E402

DASH = "demo"
REPO = "https://github.com/balexandre/ha-old-tablet-dashboard-support"


class DemoHass(server.Hass):
    """The app's cache object, filled from demo_data instead of a websocket."""

    def __init__(self):
        super().__init__({"dashboards": [DASH], "language": "en"})
        self.states = D.STATES
        self.registry = {eid: dict(r, entity_id=eid) for eid, r in D.REGISTRY.items()}
        self.area_names = dict(D.AREAS)
        self.translations = json.loads((HERE / "translations.json").read_text())
        self.lovelace = {DASH: D.DASHBOARD}
        self.connected = True

    async def fetch_missing(self, missing):
        now = time.time()
        for key in missing:
            if key[0] == "forecast":
                self.forecasts[(key[1], key[2])] = D.forecast(key[2])
                self.forecast_time[(key[1], key[2])] = now
            elif key[0] == "todo":
                self.todos[key[1]] = D.TODOS.get(key[1], [])
            elif key[0] == "template":
                self.templates[key[1]] = key[1]
            elif key[0] == "data":
                self.data[key[1:]] = self.demo_data(key[1:])
                self.data_time[key[1:]] = now

    @staticmethod
    def demo_data(key):
        kind = key[0]
        if kind == "history":
            return {eid: D.history(eid, key[2]) for eid in key[1]}
        if kind == "stats":
            out = {}
            for sid in key[1]:
                out.update(D.statistics(sid, key[2], key[3], key[4]))
            return out
        if kind == "statistic":
            return float(D.STATES.get(key[1], {}).get("state") or 0)
        if kind == "calendar":
            return [ev for ev in D.calendar_events() if ev["calendar"] in key[1]]
        if kind == "logbook":
            return D.logbook(key[1])
        return None


def app_version():
    m = re.search(r'^version:\s*"?([^"\n]+)"?', (ROOT / "legacy_dashboard" / "config.yaml").read_text(), re.M)
    return m.group(1) if m else "?"


def page_name(view, more=""):
    return "%s--%s.html" % (view, more) if more else "%s.html" % view


DEMO_CSS = """
.demobar { background: #0d9488; color: #fff; font-size: 14px; padding: 8px 14px; text-align: center; }
.demobar a { color: #fff; font-weight: 600; }
.demotoast { position: fixed; left: 50%; bottom: 24px; width: 300px; margin-left: -150px; background: #252d36;
  color: #e8eaed; border-radius: 12px; padding: 12px 16px; text-align: center; font-size: 15px; z-index: 50;
  box-shadow: 0 4px 16px rgba(0,0,0,.5); display: none; }
.demotoast.show { display: block; }
"""


class Builder:
    def __init__(self, out):
        self.out = Path(out)
        self.hass = DemoHass()
        self.version = app_version()
        self.todo = []
        self.done = set()
        self.images = {}

    def rewrite_link(self, m):
        q = parse_qs(html.unescape(m.group(1)).split("?", 1)[1])
        v = (q.get("v") or [""])[0]
        e = (q.get("e") or [""])[0]
        if (v, e) not in self.done and (v, e) not in self.todo:
            self.todo.append((v, e))
        return 'href="%s"' % page_name(v or self.first, e)

    def image_file(self, iid):
        if iid in self.images:
            return self.images[iid]
        path = self.hass.images.get(iid, "")
        name = None
        if path.startswith("/api/camera_proxy/"):
            name = D.CAMERA_IMAGES.get(path.split("/")[3].split("?")[0])
        elif path.startswith("/local/demo/"):
            name = path[len("/local/demo/"):]
        src = HERE / "images" / (name or "")
        if not name or not src.is_file():
            print("  no picture for", path)
            self.images[iid] = ""
            return ""
        dest = "img/%s%s" % (iid, src.suffix)
        shutil.copy(src, self.out / dest)
        self.images[iid] = dest
        return dest

    async def page(self, v, more):
        r = await self.hass.render(DASH, v, more)
        view = r["views"][r["vidx"]]
        vpath = render.view_path(view, r["vidx"])
        doc = server.PAGE.format(
            title=render.E("%s · Legacy Dashboard demo" % r["title"]), sv=self.version, css=r["css"] + DEMO_CSS,
            ver="demo", rev=0, dash=DASH, view=render.E(vpath), off="", tabs=r["tabs"], layout=r["layout"],
            more=render.E(more))
        doc = doc.replace('<noscript><meta http-equiv="refresh" content="30"></noscript>\n', "")
        doc = doc.replace('="/static/', '="static/')
        doc = doc.replace('<body ', '<body data-demo="1" ', 1)
        bar = ('<div class="demobar">Legacy Dashboard <b>%s</b> demo with made-up data: buttons don\'t change '
               'anything. <a href="%s">Source on GitHub</a></div>') % (html.escape(self.version), REPO)
        doc = re.sub(r'(<body[^>]*>)', lambda m: m.group(1) + "\n" + bar, doc, count=1)
        doc = doc.replace("</body>", '<div id="demotoast" class="demotoast"></div>\n</body>')
        doc = re.sub(r'href="(/\?[^"]*)"', self.rewrite_link, doc)
        doc = re.sub(r'"/img/([0-9a-f]+)"', lambda m: '"%s"' % self.image_file(m.group(1)), doc)
        name = page_name(vpath, more)
        (self.out / name).write_text(doc)
        print("  %s" % name)
        return vpath

    async def build(self):
        if self.out.exists():
            shutil.rmtree(self.out)
        (self.out / "img").mkdir(parents=True)
        shutil.copytree(APP / "static", self.out / "static")
        views = D.DASHBOARD["views"]
        self.first = render.view_path(views[0], 0)
        for i, view in enumerate(views):
            self.todo.append((render.view_path(view, i), ""))
        while self.todo:
            v, e = self.todo.pop(0)
            if (v, e) in self.done:
                continue
            self.done.add((v, e))
            await self.page(v, e)
        shutil.copy(self.out / page_name(self.first), self.out / "index.html")
        (self.out / ".nojekyll").write_text("")
        print("Demo %s: %d pages in %s" % (self.version, len(self.done), self.out))


if __name__ == "__main__":
    asyncio.run(Builder(sys.argv[1] if len(sys.argv) > 1 else ROOT / "_site").build())
