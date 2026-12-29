#!/usr/bin/env python3
"""Legacy Dashboard: serves Home Assistant dashboards as plain HTML for old tablets.

It talks to Home Assistant over the websocket API (through the Supervisor proxy
when it runs as an app), keeps the states in memory, renders the chosen
Lovelace dashboards on the server and pushes "something changed" over
Server-Sent Events. The browser only needs HTML forms, flexbox and ES5.
"""
import asyncio
import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, quote, urlparse
from zoneinfo import ZoneInfo

import aiohttp
import markdown as md
from aiohttp import web

import render

LOG = logging.getLogger("legacy")
APP_DIR = Path(__file__).parent
S6_ENV = Path("/run/s6/container_environment")


def env(name, default=""):
    """Read a variable; s6-overlay keeps the container's env in S6_ENV, not in ours."""
    if os.environ.get(name):
        return os.environ[name]
    p = S6_ENV / name
    return p.read_text().strip() if p.is_file() else default


TOKEN = env("SUPERVISOR_TOKEN") or env("HA_TOKEN")
CORE_WS = os.environ.get("CORE_WS", "ws://supervisor/core/websocket")
CORE_HTTP = os.environ.get("CORE_HTTP", "http://supervisor/core")
# The Supervisor's Core proxy forwards only /api/ paths. Files from the www
# folder (/local/...) and other frontend paths come straight from Core.
CORE_DIRECT = os.environ.get("CORE_DIRECT", "http://homeassistant:8123" if "supervisor" in CORE_HTTP else CORE_HTTP)
PORT = int(os.environ.get("PORT", "8124"))
OPTIONS_FILE = Path(os.environ.get("OPTIONS_FILE", "/data/options.json"))


def load_options():
    opts = {"dashboards": ["dashboard-kitchen"], "language": "en", "appearance": "auto", "tab_dashboards": []}
    if OPTIONS_FILE.exists():
        opts.update(json.loads(OPTIONS_FILE.read_text()))
    if os.environ.get("DASHBOARDS"):
        opts["dashboards"] = os.environ["DASHBOARDS"].split(",")
    return opts


class Hass:
    """Websocket client plus the caches the renderer reads."""

    def __init__(self, opts):
        self.opts = opts
        self.allowed_dashboards = list(opts["dashboards"])
        self.states = {}
        self.registry = {}
        self.devices = {}
        self.area_names = {}
        self.translations = {}
        self.icons = {}
        self.forecasts = {}
        self.forecast_time = {}
        self.data = {}        # history, statistics, calendars, logbook: key -> value
        self.data_time = {}   # key -> when it was fetched
        self.todos = {}
        self.templates = {}
        self.template_subs = {}
        self.lovelace = {}
        self.themes = {}
        self.default_theme = ""
        self.mdi = json.loads((APP_DIR / "mdi.json").read_text())
        self.tz = ZoneInfo(env("TZ") or "UTC")
        self.used = set()
        self.actions = {}
        self.images = {}
        self.rev = 0
        self.config_ver = ""
        self.listeners = set()
        self.connected = False
        self._ws = None
        self._id = 0
        self._pending = {}
        self._subs = {}
        self._notify_handle = None
        self._md = md.Markdown(extensions=["tables", "nl2br", "sane_lists"])

    # helpers used by render ---------------------------------------------
    def markdown(self, text):
        self._md.reset()
        return self._md.convert(text or "")

    def entity_area(self, eid):
        r = self.registry.get(eid) or {}
        if r.get("area_id"):
            return r["area_id"]
        dev = self.devices.get(r.get("device_id"))
        return dev.get("area_id") if dev else None

    # websocket plumbing -------------------------------------------------
    async def call(self, msg, timeout=20):
        if not self._ws:
            raise ConnectionError("not connected")
        self._id += 1
        mid = self._id
        fut = asyncio.get_running_loop().create_future()
        self._pending[mid] = fut
        await self._ws.send_json(dict(msg, id=mid))
        return await asyncio.wait_for(fut, timeout)

    async def subscribe(self, msg, callback):
        if not self._ws:
            raise ConnectionError("not connected")
        self._id += 1
        mid = self._id
        self._subs[mid] = callback
        fut = asyncio.get_running_loop().create_future()
        self._pending[mid] = fut
        await self._ws.send_json(dict(msg, id=mid))
        await asyncio.wait_for(fut, 20)
        return mid

    async def run(self):
        backoff = 1
        async with aiohttp.ClientSession() as session:
            self.session = session
            while True:
                try:
                    await self._connect(session)
                    backoff = 1
                except Exception as e:  # noqa: BLE001 - keep reconnecting whatever happened
                    LOG.warning("Home Assistant connection lost: %s", e)
                self._ws = None
                self.connected = False
                for fut in self._pending.values():
                    if not fut.done():
                        fut.set_exception(ConnectionError("disconnected"))
                self._pending.clear()
                self._subs.clear()
                self.template_subs.clear()
                self.notify(kind="status")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)

    async def _connect(self, session):
        async with session.ws_connect(CORE_WS, heartbeat=30, max_msg_size=0) as ws:
            first = await ws.receive_json()
            if first.get("type") != "auth_required":
                raise RuntimeError("unexpected hello: %s" % first)
            await ws.send_json({"type": "auth", "access_token": TOKEN})
            res = await ws.receive_json()
            if res.get("type") != "auth_ok":
                raise RuntimeError("auth failed: %s" % res.get("message"))
            LOG.info("Connected to Home Assistant %s", res.get("ha_version"))
            self._ws = ws
            reader = asyncio.ensure_future(self._read(ws))
            try:
                await self._load_all()
                self.connected = True
                self.notify(kind="reload")
                await reader
            finally:
                reader.cancel()

    async def _read(self, ws):
        async for msg in ws:
            if msg.type != aiohttp.WSMsgType.TEXT:
                continue
            data = json.loads(msg.data)
            for m in data if isinstance(data, list) else [data]:
                mid = m.get("id")
                if m.get("type") == "result":
                    fut = self._pending.pop(mid, None)
                    if fut and not fut.done():
                        if m.get("success"):
                            fut.set_result(m.get("result"))
                        else:
                            fut.set_exception(RuntimeError((m.get("error") or {}).get("message", "failed")))
                elif m.get("type") == "event" and mid in self._subs:
                    try:
                        self._subs[mid](m.get("event"))
                    except Exception:  # noqa: BLE001
                        LOG.exception("event handler failed")

    async def _load_all(self):
        await self.subscribe({"type": "subscribe_events", "event_type": "state_changed"}, self._on_state)
        await self.subscribe({"type": "subscribe_events", "event_type": "lovelace_updated"}, self._on_lovelace)
        await self.subscribe({"type": "subscribe_events", "event_type": "entity_registry_updated"},
                             lambda e: asyncio.ensure_future(self._load_registry()))
        await self.subscribe({"type": "subscribe_events", "event_type": "themes_updated"}, self._on_themes)
        try:
            self.tz = ZoneInfo((await self.call({"type": "get_config"})).get("time_zone") or "UTC")
        except Exception as e:  # noqa: BLE001
            LOG.warning("time zone: %s", e)
        states = await self.call({"type": "get_states"})
        self.states = {s["entity_id"]: self._slim(s) for s in states}
        await self._load_registry()
        await self._load_translations()
        await self._load_themes()
        for d in self.allowed_dashboards:
            await self._load_lovelace(d)

    async def _load_registry(self):
        ents = await self.call({"type": "config/entity_registry/list"})
        self.registry = {e["entity_id"]: e for e in ents}
        devs = await self.call({"type": "config/device_registry/list"})
        self.devices = {d["id"]: d for d in devs}
        areas = await self.call({"type": "config/area_registry/list"})
        self.area_names = {a["area_id"]: a["name"] for a in areas}

    async def _load_translations(self):
        lang = self.opts.get("language", "en")
        platforms = sorted({e.get("platform") for e in self.registry.values() if e.get("platform")})
        tr = {}
        for cat, extra in (("entity_component", {}), ("entity", {"integration": platforms})):
            try:
                res = await self.call(dict({"type": "frontend/get_translations", "language": lang, "category": cat}, **extra))
                tr.update(res.get("resources", {}))
            except Exception as e:  # noqa: BLE001
                LOG.warning("translations %s: %s", cat, e)
        self.translations = tr
        icons = {}
        for p in platforms:
            try:
                res = await self.call({"type": "frontend/get_icons", "category": "entity", "integration": p})
            except Exception:  # noqa: BLE001
                continue
            for plat, doms in (res.get("resources") or {}).items():
                for dom, keys in (doms or {}).items():
                    for key, val in (keys or {}).items():
                        if isinstance(val, dict):
                            icons[(plat, dom, key)] = val
        self.icons = icons
        LOG.info("Loaded %d translations, %d entity icons", len(tr), len(icons))

    async def _load_lovelace(self, dash):
        try:
            cfg = await self.call({"type": "lovelace/config", "url_path": dash, "force": True})
        except Exception as e:  # noqa: BLE001
            LOG.warning("dashboard %s: %s", dash, e)
            cfg = {"views": [{"title": "Not found", "cards": [
                {"type": "markdown", "content": "Dashboard **%s** couldn't be loaded: %s" % (dash, e)}]}]}
        self.lovelace[dash] = cfg
        self._bump_config()

    async def _load_themes(self):
        try:
            res = await self.call({"type": "frontend/get_themes"})
            self.themes = res.get("themes") or {}
            self.default_theme = res.get("default_theme") or ""
        except Exception as e:  # noqa: BLE001
            LOG.warning("themes: %s", e)

    def _on_themes(self, event):
        async def reload():
            await self._load_themes()
            self._bump_config()
            self.notify(kind="reload")
        asyncio.ensure_future(reload())

    def tab_groups(self):
        """[(dashboard, views)] for the tab_dashboards option (only dashboards this app may show)."""
        out = []
        for d in self.opts.get("tab_dashboards") or []:
            if d in self.allowed_dashboards and d not in [g[0] for g in out]:
                out.append((d, (self.lovelace.get(d) or {}).get("views") or []))
        return out if len(out) > 1 else None

    def appearance(self, view, dash=None):
        """'light' or 'dark' for a view.

        The appearance option can force one. With 'auto', the view's Home
        Assistant theme decides: a theme with a light background gives the
        light palette. That way an automation that switches view themes by the
        sun (day theme / night theme) switches this page too. No theme: dark.
        """
        forced = self.opts.get("appearance", "auto")
        if forced in ("light", "dark"):
            return forced
        # Dashboards in one tab bar look alike: a view without a theme takes the
        # theme of the first tab dashboard's first view. Otherwise a view
        # without a theme uses Home Assistant's default theme, as in HA.
        name = (view or {}).get("theme")
        groups = self.tab_groups() or []
        if not name and dash and dash in [g[0] for g in groups[1:]] and groups[0][1]:
            name = groups[0][1][0].get("theme")
        name = name or self.default_theme
        theme = self.themes.get(name or "")
        if not isinstance(theme, dict):
            return "dark"
        modes = theme.get("modes") or {}
        if modes:
            # A theme with both modes follows the viewer's system in HA; old
            # tablets can't tell us theirs, so use the one the theme has.
            if "dark" in modes:
                return "dark"
            theme = dict(theme, **(modes.get("light") or {}))
        for key in ("lovelace-background", "primary-background-color", "card-background-color"):
            rgb = render.color_rgb(self._theme_value(theme, key))
            if not rgb and key != "lovelace-background":
                # Themes often also give "r, g, b" in rgb-<name>.
                rgb = render.color_rgb("rgb(%s)" % (self._theme_value(theme, "rgb-" + key) or ""))
            if rgb:
                lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
                return "light" if lum > 140 else "dark"
        return "dark"

    @staticmethod
    def _theme_value(theme, key, depth=0):
        """A theme variable, with var(--other) followed inside the same theme."""
        val = theme.get(key)
        m = re.match(r"^\s*var\(\s*--([\w-]+)\s*(?:,\s*(.+?))?\s*\)\s*$", val) if isinstance(val, str) else None
        if m and depth < 5:
            return Hass._theme_value(theme, m.group(1), depth + 1) or m.group(2)
        return val

    def _bump_config(self):
        blob = json.dumps([self.lovelace, self.themes, self.default_theme], sort_keys=True) + static_version()
        self.config_ver = hashlib.sha1(blob.encode()).hexdigest()[:10]

    @staticmethod
    def _slim(s):
        return {"state": s["state"], "attributes": s.get("attributes") or {},
                "lc": s.get("last_changed"), "lu": s.get("last_updated")}

    def _on_state(self, event):
        data = event.get("data") or {}
        eid = data.get("entity_id")
        new = data.get("new_state")
        if new is None:
            self.states.pop(eid, None)
        else:
            self.states[eid] = self._slim(new)
        if eid in self.used:
            if eid.startswith("todo."):
                self.todos.pop(eid, None)
            if eid.startswith("weather."):
                for key in [k for k in self.forecasts if k[0] == eid]:
                    if time.time() - self.forecast_time.get(key, 0) > 600:
                        self.forecasts.pop(key, None)
            self.notify()

    def _on_lovelace(self, event):
        dash = (event.get("data") or {}).get("url_path")
        if dash in self.allowed_dashboards:
            async def reload():
                await self._load_lovelace(dash)
                self.notify(kind="reload")
            asyncio.ensure_future(reload())

    # data the renderer asks for --------------------------------------------
    async def fetch_missing(self, missing):
        for key in missing:
            try:
                if key[0] == "forecast":
                    _, eid, ftype = key
                    res = await self.call({"type": "call_service", "domain": "weather", "service": "get_forecasts",
                                           "service_data": {"type": ftype}, "target": {"entity_id": eid},
                                           "return_response": True})
                    resp = (res or {}).get("response") or {}
                    self.forecasts[(eid, ftype)] = (resp.get(eid) or {}).get("forecast") or []
                    self.forecast_time[(eid, ftype)] = time.time()
                elif key[0] == "todo":
                    res = await self.call({"type": "todo/item/list", "entity_id": key[1]})
                    self.todos[key[1]] = res.get("items") or []
                elif key[0] == "template":
                    await self._sub_template(key[1])
                elif key[0] == "data":
                    self.data[key[1:]] = await self._fetch_data(key[1:])
                    self.data_time[key[1:]] = time.time()
            except Exception as e:  # noqa: BLE001
                LOG.warning("fetch %s failed: %s", key[0], e)
                if key[0] == "data":
                    self.data[key[1:]] = None if key[1] == "statistic" else []
                    self.data_time[key[1:]] = time.time()
                if key[0] == "forecast":
                    self.forecasts[(key[1], key[2])] = []
                elif key[0] == "todo":
                    self.todos[key[1]] = []
                elif key[0] == "template":
                    self.templates[key[1]] = "Template error: %s" % e

    async def _fetch_data(self, key):
        """History, statistics, calendar events and logbook entries for one card."""
        kind = key[0]
        now = datetime.now(timezone.utc)
        if kind == "history":
            _, eids, hours = key
            res = await self.call({"type": "history/history_during_period",
                                   "start_time": (now - timedelta(hours=hours)).isoformat(),
                                   "entity_ids": list(eids), "minimal_response": True, "no_attributes": True,
                                   "significant_changes_only": False}, timeout=30)
            # compressed rows: {"s": state, "lu": seconds} (first row may have "lc")
            return {eid: [(r.get("lu") or r.get("lc") or 0, r.get("s")) for r in rows] for eid, rows in (res or {}).items()}
        if kind == "stats":
            _, ids, period, days, types = key
            res = await self.call({"type": "recorder/statistics_during_period",
                                   "start_time": (now - timedelta(days=days)).isoformat(),
                                   "statistic_ids": list(ids), "period": period, "types": list(types)}, timeout=30)
            return res or {}
        if kind == "statistic":
            _, sid, period_json, stat_type = key
            msg = {"type": "recorder/statistic_during_period", "statistic_id": sid, "types": [stat_type]}
            msg.update(json.loads(period_json))
            res = await self.call(msg, timeout=30)
            return (res or {}).get(stat_type)
        if kind == "calendar":
            _, eids, days = key
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=days)
            events = []
            for eid in eids:
                url = "%s/api/calendars/%s?start=%s&end=%s" % (CORE_HTTP, eid, quote(start.isoformat()), quote(end.isoformat()))
                async with self.session.get(url, headers={"Authorization": "Bearer " + TOKEN}) as r:
                    if r.status == 200:
                        for ev in await r.json():
                            ev["calendar"] = eid
                            events.append(ev)
            return events
        if kind == "logbook":
            _, eids, hours = key
            res = await self.call({"type": "logbook/get_events", "entity_ids": list(eids),
                                   "start_time": (now - timedelta(hours=hours)).isoformat(),
                                   "end_time": now.isoformat()}, timeout=30)
            return res or []
        return None

    async def _sub_template(self, tpl):
        if tpl in self.template_subs:
            return
        got = asyncio.get_running_loop().create_future()

        def on_event(ev):
            if "result" in ev:
                out = ev["result"]
            else:
                out = "Template error: %s" % ev.get("error", "")
            out = out if isinstance(out, str) else json.dumps(out)
            changed = self.templates.get(tpl) != out
            self.templates[tpl] = out
            if not got.done():
                got.set_result(True)
            elif changed:
                self.notify()

        self.template_subs[tpl] = await self.subscribe(
            {"type": "render_template", "template": tpl, "strict": False, "report_errors": True}, on_event)
        try:
            await asyncio.wait_for(got, 10)
        except asyncio.TimeoutError:
            self.templates.setdefault(tpl, "")

    # change notifications --------------------------------------------------
    def notify(self, kind="change"):
        """Tell browsers something changed (debounced)."""
        if kind == "change":
            if self._notify_handle:
                return
            def fire():
                self._notify_handle = None
                self.rev += 1
                self._broadcast({"rev": self.rev, "ver": self.config_ver})
            self._notify_handle = asyncio.get_running_loop().call_later(0.3, fire)
        else:
            self.rev += 1
            self._broadcast({"rev": self.rev, "ver": self.config_ver, "ok": self.connected})

    def _broadcast(self, msg):
        for q in list(self.listeners):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                self.listeners.discard(q)

    # rendering ---------------------------------------------------------------
    async def render(self, dash, v, more=None):
        cfg = self.lovelace.get(dash) or {"views": []}
        views = cfg.get("views") or []
        if cfg.get("strategy") and not views:
            views = [{"title": "Strategy", "cards": [{"type": "markdown", "content":
                     "This dashboard is generated by a strategy. Take control of it in Home Assistant to show it here."}]}]
        vidx, view = render.find_view(views, v)
        for _ in range(4):
            ctx = render.Ctx(self, dash, render.view_path(view, vidx))
            layout, cards, css = render.render_view(ctx, view, vidx, more)
            tabs = render.render_tabs(ctx, dash, views, vidx, self.tab_groups())
            if not ctx.missing or not self.connected:
                break
            await self.fetch_missing(ctx.missing)
        self.used |= ctx.used
        self.actions.update(ctx.actions)
        self.images.update(ctx.images)
        if len(self.actions) > 5000:
            self.actions = dict(ctx.actions)
        return {"layout": layout, "cards": cards, "css": css, "tabs": tabs, "views": views, "vidx": vidx,
                "title": (view.get("title") or cfg.get("title") or dash), "mode": self.appearance(view, dash)}


def static_version():
    h = hashlib.sha1()
    for p in sorted((APP_DIR / "static").glob("*")) + [APP_DIR / "render.py"]:
        h.update(("%s%s" % (p.name, p.stat().st_mtime)).encode())
    return h.hexdigest()[:8]


THEME_COLORS = {"dark": "#0e1216", "light": "#eef1f5"}
# iOS home-screen apps: white status bar text on dark pages, black on light ones.
STATUS_BAR = {"dark": "black-translucent", "light": "default"}

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="{status_bar}">
<meta name="apple-mobile-web-app-title" content="{title}">
<meta name="theme-color" content="{theme_color}">
<title>{title}</title>
<link rel="apple-touch-icon" href="/static/apple-touch-icon-180.png">
<link rel="apple-touch-icon" sizes="152x152" href="/static/apple-touch-icon-152.png">
<link rel="apple-touch-icon" sizes="167x167" href="/static/apple-touch-icon-167.png">
<link rel="apple-touch-icon" sizes="180x180" href="/static/apple-touch-icon-180.png">
<link rel="icon" type="image/png" sizes="192x192" href="/static/icon-192.png">
<link rel="icon" type="image/png" sizes="32x32" href="/static/favicon-32.png">
<link rel="icon" type="image/svg+xml" href="/static/icon.svg">
<noscript><meta http-equiv="refresh" content="30"></noscript>
<link rel="stylesheet" href="/static/style.css?{sv}">
<style>{css}</style>
</head>
<body class="theme-{mode}" data-ver="{ver}" data-rev="{rev}" data-d="{dash}" data-v="{view}" data-e="{more}">
<div id="offline" class="offline{off}">Reconnecting to Home Assistant…</div>
{tabs}
<main id="view">{layout}</main>
<script src="/static/app.js?{sv}"></script>
</body></html>
"""


def pick_dash(request, hass):
    d = request.query.get("d") or hass.allowed_dashboards[0]
    if d not in hass.allowed_dashboards:
        raise web.HTTPNotFound(text="Dashboard %s isn't in the app's dashboards option" % d)
    return d


async def page(request):
    hass = request.app["hass"]
    dash = pick_dash(request, hass)
    v = request.query.get("v", "")
    more = request.query.get("e", "")
    r = await hass.render(dash, v, more)
    html = PAGE.format(title=render.E(r["title"]), mode=r["mode"], theme_color=THEME_COLORS[r["mode"]], status_bar=STATUS_BAR[r["mode"]], sv=static_version(), css=r["css"], ver=hass.config_ver,
                       rev=hass.rev, dash=render.E(dash), view=render.E(render.view_path(r["views"][r["vidx"]], r["vidx"]) if r["views"] else ""),
                       off="" if hass.connected else " show", tabs=r["tabs"], layout=r["layout"],
                       more=render.E(more))
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})


async def frag(request):
    hass = request.app["hass"]
    dash = pick_dash(request, hass)
    r = await hass.render(dash, request.query.get("v", ""), request.query.get("e", ""))
    cards = {cid: {"h": render.h12(html), "html": html} for cid, html in r["cards"].items()}
    return web.json_response({"ver": hass.config_ver, "rev": hass.rev, "ok": hass.connected, "cards": cards},
                             headers={"Cache-Control": "no-store"})


async def rev(request):
    hass = request.app["hass"]
    return web.json_response({"ver": hass.config_ver, "rev": hass.rev, "ok": hass.connected},
                             headers={"Cache-Control": "no-store"})


async def events(request):
    hass = request.app["hass"]
    resp = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache",
                                       "Connection": "keep-alive"})
    await resp.prepare(request)
    q = asyncio.Queue(maxsize=200)
    hass.listeners.add(q)
    # 2 KB of padding: some old Android browsers buffer the start of a stream.
    await resp.write(b":" + b" " * 2048 + b"\nretry: 3000\n\n")
    hello = {"rev": hass.rev, "ver": hass.config_ver, "ok": hass.connected}
    await resp.write(("data: %s\n\n" % json.dumps(hello)).encode())
    try:
        while True:
            try:
                msg = await asyncio.wait_for(q.get(), 25)
                await resp.write(("data: %s\n\n" % json.dumps(msg)).encode())
            except asyncio.TimeoutError:
                beat = {"rev": hass.rev, "ver": hass.config_ver, "ok": hass.connected}
                await resp.write(("data: %s\n\n" % json.dumps(beat)).encode())
    except (ConnectionResetError, asyncio.CancelledError, RuntimeError):
        pass
    finally:
        hass.listeners.discard(q)
    return resp


async def do(request):
    hass = request.app["hass"]
    form = await request.post() or request.query
    aid = form.get("a", "")
    act = hass.actions.get(aid)
    if act is None:
        # The page may be older than this process: render the dashboards again,
        # starting with the page the form came from (it may have a panel open).
        ref = parse_qs(urlparse(request.headers.get("Referer") or "").query)
        if (ref.get("d") or [""])[0] in hass.allowed_dashboards:
            await hass.render(ref["d"][0], (ref.get("v") or [""])[0], (ref.get("e") or [""])[0])
        act = hass.actions.get(aid)
    if act is None:
        for d in hass.allowed_dashboards:
            for i, _ in enumerate((hass.lovelace.get(d) or {}).get("views") or []):
                await hass.render(d, str(i))
        act = hass.actions.get(aid)
    ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if act is None:
        if ajax:
            return web.json_response({"ok": False, "error": "unknown action"}, status=400)
        raise web.HTTPSeeOther(request.headers.get("Referer") or "/")
    data = dict(act.get("data") or {})
    if act.get("volume_delta") is not None:
        eid = (act.get("target") or {}).get("entity_id")
        cur = ((hass.states.get(eid) or {}).get("attributes") or {}).get("volume_level") or 0
        data["volume_level"] = round(min(1.0, max(0.0, float(cur) + float(act["volume_delta"]))), 2)
    if act.get("delta"):
        # +/- buttons: add the step to the value at the moment of the tap, so
        # quick repeated taps add up. delta = {field, step, attr?, min?, max?}
        dl = act["delta"]
        eid = (act.get("target") or {}).get("entity_id")
        st = hass.states.get(eid) or {}
        raw = (st.get("attributes") or {}).get(dl["attr"]) if dl.get("attr") else st.get("state")
        try:
            v = float(raw) + float(dl["step"])
        except (TypeError, ValueError):
            v = None
        if v is not None:
            if dl.get("min") is not None:
                v = max(float(dl["min"]), v)
            if dl.get("max") is not None:
                v = min(float(dl["max"]), v)
            data[dl["field"]] = round(v, 4)
    if act.get("form_field"):
        value = (form.get(act["form_field"]) or "").strip()
        if not value:
            return web.json_response({"ok": True}) if ajax else web.HTTPSeeOther(request.headers.get("Referer") or "/")
        data["item"] = value[:200]
    msg = {"type": "call_service", "domain": act["domain"], "service": act["service"], "service_data": data}
    if act.get("target"):
        msg["target"] = act["target"]
    err = None
    try:
        await hass.call(msg)
    except Exception as e:  # noqa: BLE001
        err = str(e)
        LOG.warning("action %s.%s failed: %s", act["domain"], act["service"], e)
    if act["domain"] == "todo":
        for eid in [t for t in hass.todos]:
            hass.todos.pop(eid, None)
        hass.notify()
    if ajax:
        return web.json_response({"ok": err is None, "error": err})
    raise web.HTTPSeeOther(request.headers.get("Referer") or "/")


async def img(request):
    hass = request.app["hass"]
    path = hass.images.get(request.match_info["iid"])
    if not path:
        raise web.HTTPNotFound()
    base = CORE_HTTP if path.startswith("/api/") else CORE_DIRECT
    async with hass.session.get(base + path, headers={"Authorization": "Bearer " + TOKEN}) as r:
        body = await r.read()
        return web.Response(body=body, status=r.status, content_type=r.content_type,
                            headers={"Cache-Control": "max-age=10"})


async def static(request):
    name = request.match_info["name"]
    p = APP_DIR / "static" / name
    if "/" in name or not p.is_file():
        raise web.HTTPNotFound()
    ctype = STATIC_TYPES.get(p.suffix, "application/octet-stream")
    return web.Response(body=p.read_bytes(), content_type=ctype, headers={"Cache-Control": "max-age=86400"})


STATIC_TYPES = {".css": "text/css", ".js": "application/javascript", ".png": "image/png", ".svg": "image/svg+xml"}


def static_alias(name):
    """Serve a static file at a fixed root path that browsers ask for on their own."""
    async def handler(request):
        p = APP_DIR / "static" / name
        return web.Response(body=p.read_bytes(), content_type="image/png", headers={"Cache-Control": "max-age=86400"})
    return handler


async def start_hass(app):
    app["hass_task"] = asyncio.ensure_future(app["hass"].run())


async def stop_hass(app):
    app["hass_task"].cancel()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    opts = load_options()
    hass = Hass(opts)
    app = web.Application()
    app["hass"] = hass
    app.router.add_get("/", page)
    app.router.add_get("/frag", frag)
    app.router.add_get("/rev", rev)
    app.router.add_get("/events", events)
    app.router.add_post("/do", do)
    app.router.add_get("/img/{iid}", img)
    app.router.add_get("/static/{name}", static)
    # Old browsers look for these at the root, whatever the page links to.
    app.router.add_get("/favicon.ico", static_alias("favicon-32.png"))
    app.router.add_get("/apple-touch-icon.png", static_alias("apple-touch-icon-180.png"))
    app.router.add_get("/apple-touch-icon-precomposed.png", static_alias("apple-touch-icon-180.png"))
    app.on_startup.append(start_hass)
    app.on_cleanup.append(stop_hass)
    LOG.info("Serving %s on port %d", ", ".join(opts["dashboards"]), PORT)
    web.run_app(app, port=PORT, access_log=None, print=None)


if __name__ == "__main__":
    main()
