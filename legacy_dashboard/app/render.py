"""Turn a Lovelace dashboard config into plain HTML that old browsers can show.

Everything is rendered here, on the server. The page only needs HTML forms and
flexbox CSS; app.js (ES5) adds live refresh on top. Buttons are forms that POST
an action id to /do. The id is a hash of the action the server rendered, so a
client can only run actions that are on a dashboard.
"""
import hashlib
import html
import json
import re
from datetime import datetime, timedelta, timezone

E = html.escape

TOGGLE_DOMAINS = {"light", "switch", "fan", "input_boolean", "automation", "group",
                  "humidifier", "siren", "cover", "valve"}
RUN_DOMAINS = {"scene": ("turn_on", "Activate"), "script": ("turn_on", "Run"),
               "button": ("press", "Press"), "input_button": ("press", "Press")}
ON_STATES = {"on", "open", "opening", "closing", "playing", "home", "unlocked", "cleaning",
             "returning", "heat", "cool", "heat_cool", "auto", "dry", "fan_only", "run",
             "running", "armed_home", "armed_away", "armed_night", "armed_vacation",
             "armed_custom_bypass", "triggered"}

DOMAIN_ICONS = {
    "light": ("lightbulb", "lightbulb-outline"), "switch": ("toggle-switch-variant", "toggle-switch-variant-off"),
    "fan": ("fan", "fan-off"), "input_boolean": ("check-circle-outline", "close-circle-outline"),
    "automation": ("robot", "robot-off"), "script": "script-text", "scene": "palette",
    "button": "gesture-tap-button", "input_button": "gesture-tap-button", "person": "account",
    "device_tracker": "account", "sun": "white-balance-sunny", "climate": "thermostat",
    "cover": ("window-shutter-open", "window-shutter"), "lock": ("lock-open-variant", "lock"),
    "media_player": "speaker", "vacuum": "robot-vacuum", "camera": "video",
    "alarm_control_panel": ("shield-home", "shield-off"), "todo": "clipboard-list",
    "calendar": "calendar", "number": "ray-vertex", "input_number": "ray-vertex",
    "select": "format-list-bulleted", "input_select": "format-list-bulleted",
    "update": "package-up", "event": "eye-check", "image": "image", "siren": "bullhorn",
    "zone": "map-marker-radius", "timer": "timer-outline", "counter": "counter",
    "input_text": "form-textbox", "input_datetime": "calendar-clock", "time": "clock-outline",
    "binary_sensor": ("checkbox-marked-circle", "radiobox-blank"), "sensor": "eye",
}
SENSOR_DC_ICONS = {
    "temperature": "thermometer", "humidity": "water-percent", "battery": "battery",
    "power": "flash", "energy": "lightning-bolt", "monetary": "cash", "timestamp": "clock",
    "date": "calendar", "duration": "timer-outline", "illuminance": "brightness-5",
    "pressure": "gauge", "atmospheric_pressure": "gauge", "voltage": "sine-wave",
    "current": "current-ac", "carbon_dioxide": "molecule-co2", "pm25": "blur",
    "wind_speed": "weather-windy", "signal_strength": "wifi", "enum": "format-list-bulleted",
    "distance": "arrow-left-right", "speed": "speedometer", "weight": "weight",
}
BINARY_DC_ICONS = {
    "door": ("door-open", "door-closed"), "garage_door": ("garage-open", "garage"),
    "window": ("window-open", "window-closed"), "motion": ("motion-sensor", "motion-sensor-off"),
    "occupancy": ("home", "home-outline"), "presence": ("home", "home-outline"),
    "connectivity": ("check-network-outline", "close-network-outline"),
    "power": ("power-plug", "power-plug-off"), "plug": ("power-plug", "power-plug-off"),
    "moisture": ("water", "water-off"), "problem": ("alert-circle", "check-circle"),
    "lock": ("lock-open", "lock"), "battery": ("battery-outline", "battery"),
    "running": ("play", "stop"), "smoke": ("smoke-detector-variant-alert", "smoke-detector-variant"),
}
WEATHER_ICONS = {
    "clear-night": "weather-night", "cloudy": "weather-cloudy", "exceptional": "alert-circle-outline",
    "fog": "weather-fog", "hail": "weather-hail", "lightning": "weather-lightning",
    "lightning-rainy": "weather-lightning-rainy", "partlycloudy": "weather-partly-cloudy",
    "pouring": "weather-pouring", "rainy": "weather-rainy", "snowy": "weather-snowy",
    "snowy-rainy": "weather-snowy-rainy", "sunny": "weather-sunny", "windy": "weather-windy",
    "windy-variant": "weather-windy-variant",
}
# Default widths (of 12) in a sections view, roughly what HA uses.
DEFAULT_COLUMNS = {"tile": 6, "button": 3, "sensor": 6, "entity": 6, "light": 6, "gauge": 6}

# HA's named colours (frontend ha-style), tuned a little for a dark page.
NAMED_COLORS = {
    "primary": (3, 169, 244), "accent": (255, 152, 0), "red": (244, 67, 54), "pink": (233, 30, 99),
    "purple": (146, 107, 199), "deep-purple": (110, 65, 171), "indigo": (63, 81, 181),
    "blue": (33, 150, 243), "light-blue": (3, 169, 244), "cyan": (0, 188, 212), "teal": (0, 150, 136),
    "green": (76, 175, 80), "light-green": (139, 195, 74), "lime": (205, 220, 57),
    "yellow": (255, 235, 59), "amber": (255, 193, 7), "orange": (255, 152, 0),
    "deep-orange": (255, 111, 34), "brown": (121, 85, 72), "light-grey": (189, 189, 189),
    "grey": (158, 158, 158), "dark-grey": (96, 96, 96), "blue-grey": (96, 125, 139),
    "black": (0, 0, 0), "white": (255, 255, 255),
}


def color_rgb(value):
    """'green', '#4caf50', '#4cf' or [r, g, b] -> (r, g, b), or None."""
    if isinstance(value, (list, tuple)) and len(value) == 3:
        return tuple(int(v) for v in value)
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    if v in NAMED_COLORS:
        return NAMED_COLORS[v]
    m = re.match(r"^#([0-9a-f]{3}|[0-9a-f]{6})$", v)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.match(r"^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$", v)
    if m:
        return tuple(int(x) for x in m.groups())
    return None


DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def h12(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:12]


def humanize(s):
    s = str(s).replace("_", " ")
    return s[:1].upper() + s[1:]


def parse_dt(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def rel_text(seconds):
    """Same wording as relText() in app.js."""
    s = abs(seconds)
    if s < 60:
        return "now"
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if s >= size:
            n = int(round(s / size)) if size == 60 else int(s // size)
            break
    word = "%d %s%s" % (n, unit, "" if n == 1 else "s")
    return ("in " + word) if seconds > 0 else (word + " ago")


class Ctx:
    """One render pass. Collects used entities, actions, images and missing data."""

    def __init__(self, data, dash, view_path):
        self.d = data
        self.dash = dash
        self.view_path = view_path
        self.used = set()
        self.missing = set()
        self.actions = {}
        self.images = {}
        self.now = datetime.now(timezone.utc)

    # data access -------------------------------------------------------
    def st(self, eid):
        if not eid:
            return None
        self.used.add(eid)
        return self.d.states.get(eid)

    def state(self, eid):
        s = self.st(eid)
        return s["state"] if s else "unavailable"

    def attrs(self, eid):
        s = self.st(eid)
        return s["attributes"] if s else {}

    def reg(self, eid):
        return self.d.registry.get(eid) or {}

    def tr(self, key):
        return self.d.translations.get(key)

    def need(self, key):
        """Data not cached yet: the server fetches it and renders again."""
        self.missing.add(key)

    # actions / images --------------------------------------------------
    def action(self, act):
        aid = h12(act)
        self.actions[aid] = act
        return aid

    def image(self, path):
        if not path:
            return ""
        if path.startswith("http://") or path.startswith("https://"):
            return path
        iid = h12(path)
        self.images[iid] = path
        return "/img/" + iid

    def more_href(self, eid):
        return "/?d=%s&v=%s&e=%s" % (self.dash, self.view_path, eid)

    def close_href(self):
        return "/?d=%s&v=%s" % (self.dash, self.view_path)

    # formatting --------------------------------------------------------
    def local(self, d):
        return d.astimezone(self.d.tz)

    def name(self, eid, override=None):
        if override:
            return override
        a = self.attrs(eid)
        return a.get("friendly_name") or eid

    def unit(self, eid):
        return self.attrs(eid).get("unit_of_measurement") or ""

    def fmt_number(self, eid, raw):
        try:
            v = float(raw)
        except (TypeError, ValueError):
            return None
        opts = (self.reg(eid).get("options") or {}).get("sensor") or {}
        prec = opts.get("display_precision")
        if prec is None:
            prec = opts.get("suggested_display_precision")
        if prec is not None:
            return "%.*f" % (int(prec), v)
        return str(raw)

    def tstate(self, eid, state=None):
        """Translated state text, without unit."""
        if state is None:
            state = self.state(eid)
        dom = eid.split(".")[0]
        if state in ("unavailable", "unknown"):
            return "Unavailable" if state == "unavailable" else "Unknown"
        reg = self.reg(eid)
        keys = []
        if reg.get("translation_key") and reg.get("platform"):
            keys.append("component.%s.entity.%s.%s.state.%s" % (reg["platform"], dom, reg["translation_key"], state))
        dc = self.attrs(eid).get("device_class")
        if dc:
            keys.append("component.%s.entity_component.%s.state.%s" % (dom, dc, state))
        keys.append("component.%s.entity_component._.state.%s" % (dom, state))
        for k in keys:
            v = self.tr(k)
            if v:
                return v
        return humanize(state)

    def state_html(self, eid, attribute=None):
        """State with unit; timestamps become live relative times."""
        st = self.st(eid)
        if not st:
            return "Not found"
        if attribute:
            v = st["attributes"].get(attribute)
            return E("" if v is None else str(v))
        s = st["state"]
        a = st["attributes"]
        dom = eid.split(".")[0]
        dc = a.get("device_class")
        if dom == "sensor" and dc == "timestamp" and s not in ("unknown", "unavailable"):
            d = parse_dt(s)
            if d:
                return self.rel_html(d)
        if dom == "sensor" and dc == "date" and s not in ("unknown", "unavailable"):
            try:
                d = datetime.strptime(s, "%Y-%m-%d")
                return "%s %d %s" % (DAYS[d.weekday()], d.day, MONTHS[d.month - 1])
            except ValueError:
                pass
        if dom in ("sensor", "number", "input_number") and "options" not in a:
            n = self.fmt_number(eid, s)
            if n is not None:
                u = self.unit(eid)
                return E(n + ("" if not u else ("" if u == "%" else " ") + u))
        text = self.tstate(eid, s)
        if dom == "light" and s == "on" and a.get("brightness"):
            text += " · %d%%" % round(a["brightness"] / 2.55)
        if dom == "climate" and a.get("current_temperature") is not None:
            text += " · %s °" % a["current_temperature"]
        if dom == "weather" and a.get("temperature") is not None:
            text += " · %s %s" % (a["temperature"], a.get("temperature_unit", ""))
        if dom == "cover" and a.get("current_position") is not None and s == "open":
            text += " · %s%%" % a["current_position"]
        if dom == "media_player" and s in ("playing", "paused") and a.get("media_title"):
            text += " · " + " – ".join(x for x in (a.get("media_title"), a.get("media_artist")) if x)
        return E(text)

    def rel_html(self, d):
        secs = (d - self.now).total_seconds()
        return '<span class="rt" data-t="%d">%s</span>' % (int(d.timestamp()), E(rel_text(secs)))

    def is_on(self, eid):
        return self.state(eid) in ON_STATES

    def icon(self, eid=None, override=None, state=None):
        name = override
        if not name and eid:
            name = self.reg(eid).get("icon") or self.attrs(eid).get("icon")
        if not name and eid:
            name = self.default_icon(eid, state)
        path = self.d.mdi.get(name.split(":", 1)[-1]) if name and name.startswith("mdi:") else None
        if not path and eid:  # e.g. hue:bulb-... icons: only MDI is bundled
            path = self.d.mdi.get(self.default_icon(eid, state))
        if not path:
            path = self.d.mdi.get((name or "").split(":", 1)[-1]) or self.d.mdi["bookmark"]
        return '<svg class="ic" viewBox="0 0 24 24"><path d="%s"/></svg>' % path

    def default_icon(self, eid, state=None):
        dom = eid.split(".")[0]
        st = state if state is not None else self.state(eid)
        a = self.attrs(eid)
        dc = a.get("device_class")
        reg = self.reg(eid)
        ti = self.d.icons.get((reg.get("platform"), dom, reg.get("translation_key")))
        if ti and ((ti.get("state") or {}).get(st) or ti.get("default")):
            return (ti.get("state") or {}).get(st) or ti.get("default")
        if dom == "weather":
            return WEATHER_ICONS.get(st, "weather-cloudy")
        if dom == "binary_sensor" and dc in BINARY_DC_ICONS:
            on, off = BINARY_DC_ICONS[dc]
            return on if st == "on" else off
        if dom == "sensor" and dc in SENSOR_DC_ICONS:
            return SENSOR_DC_ICONS[dc]
        if dom == "sun":
            return "white-balance-sunny" if st == "above_horizon" else "weather-night"
        if dom == "person" or dom == "device_tracker":
            return "account" if st == "home" else "account-arrow-right"
        ic = DOMAIN_ICONS.get(dom, "bookmark")
        if isinstance(ic, tuple):
            return ic[0] if st in ON_STATES or st == "unlocked" else ic[1]
        return ic


# --------------------------------------------------------------------------
# Actions


def entity_toggle_action(ctx, eid):
    dom = eid.split(".")[0]
    if dom in TOGGLE_DOMAINS:
        return {"domain": "homeassistant" if dom == "group" else dom, "service": "toggle", "target": {"entity_id": eid}}
    if dom in RUN_DOMAINS:
        return {"domain": dom, "service": RUN_DOMAINS[dom][0], "target": {"entity_id": eid}}
    if dom == "lock":
        return {"domain": "lock", "service": "unlock" if ctx.state(eid) == "locked" else "lock", "target": {"entity_id": eid}}
    if dom == "media_player":
        return {"domain": "media_player", "service": "media_play_pause", "target": {"entity_id": eid}}
    if dom == "vacuum":
        svc = "return_to_base" if ctx.state(eid) == "cleaning" else "start"
        return {"domain": "vacuum", "service": svc, "target": {"entity_id": eid}}
    return None


def resolve_tap(ctx, cfg, eid, key="tap_action", default="more-info"):
    """Turn a Lovelace tap_action into ('post', action_id, confirm) / ('link', href) / None."""
    ta = cfg.get(key) or {"action": default}
    kind = ta.get("action", default)
    confirm = ""
    if ta.get("confirmation"):
        c = ta["confirmation"]
        confirm = c.get("text") if isinstance(c, dict) and c.get("text") else "Are you sure?"
    if kind in ("more-info", "toggle"):
        target = ta.get("entity") or eid
        if not target:
            return None
        act = entity_toggle_action(ctx, target)
        return ("post", ctx.action(act), confirm) if act else None
    if kind in ("perform-action", "call-service"):
        svc = ta.get("perform_action") or ta.get("service") or ""
        if "." not in svc:
            return None
        dom, name = svc.split(".", 1)
        act = {"domain": dom, "service": name, "data": ta.get("data") or ta.get("service_data") or {},
               "target": ta.get("target") or {}}
        return ("post", ctx.action(act), confirm)
    if kind == "navigate":
        return ("link", nav_href(ctx, ta.get("navigation_path", "")))
    if kind == "url" and ta.get("url_path"):
        return ("link", ta["url_path"])
    return None


def nav_href(ctx, path):
    path = path or ""
    m = re.match(r"^/([^/?#]+)/?([^/?#]*)", path)
    if m and m.group(1) in ctx.d.allowed_dashboards:
        dash, view = m.group(1), m.group(2)
        return "/?d=%s%s" % (dash, ("&v=" + view) if view else "")
    return "#"


def wrap_tap(ctx, tap, inner, cls, style=""):
    """Wrap clickable content in a form button or a link."""
    st = (' style="%s"' % style) if style else ""
    if not tap:
        return '<div class="%s"%s>%s</div>' % (cls, st, inner)
    # Old WebKit (iOS 9-10, Android 4.4) can't lay out a <button> as a flex box,
    # so the styled element is a span inside a plain button or link.
    body = '<span class="%s"%s>%s</span>' % (cls, st, inner)
    if tap[0] == "link":
        return '<a class="tap" href="%s">%s</a>' % (E(tap[1]), body)
    conf = (' data-confirm="%s"' % E(tap[2])) if tap[2] else ""
    return ('<form method="post" action="/do" class="f"%s><input type="hidden" name="a" value="%s">'
            '<button type="submit" class="tap">%s</button></form>') % (conf, tap[1], body)


def post_button(ctx, act, inner, cls, confirm=""):
    return wrap_tap(ctx, ("post", ctx.action(act), confirm), inner, cls)


# --------------------------------------------------------------------------
# Conditions


def check_conditions(ctx, conds):
    for c in conds or []:
        if not check_condition(ctx, c):
            return False
    return True


def check_condition(ctx, c):
    ctype = c.get("condition") or ("state" if "entity" in c else None)
    if ctype in ("state", None):
        if "entity" not in c:
            return True
        s = ctx.state(c["entity"])
        if "state" in c:
            want = c["state"] if isinstance(c["state"], list) else [c["state"]]
            return s in [str(w) for w in want]
        if "state_not" in c:
            want = c["state_not"] if isinstance(c["state_not"], list) else [c["state_not"]]
            return s not in [str(w) for w in want]
        return True
    if ctype == "numeric_state":
        try:
            v = float(ctx.state(c["entity"]))
        except (TypeError, ValueError, KeyError):
            return False
        if "above" in c and not v > float(c["above"]):
            return False
        if "below" in c and not v < float(c["below"]):
            return False
        return True
    if ctype == "and":
        return check_conditions(ctx, c.get("conditions"))
    if ctype == "or":
        return any(check_condition(ctx, x) for x in c.get("conditions") or [])
    if ctype == "not":
        return not check_conditions(ctx, c.get("conditions"))
    return True  # screen, user, location: can't judge here, so show the card


# --------------------------------------------------------------------------
# Cards


def card_html(ctx, cfg):
    """Render one card to HTML ('' when it should not show)."""
    if not isinstance(cfg, dict):
        return ""
    if cfg.get("visibility") and not check_conditions(ctx, cfg["visibility"]):
        return ""
    t = cfg.get("type", "")
    fn = CARDS.get(t)
    if fn:
        try:
            return fn(ctx, cfg)
        except Exception as e:  # one broken card must not break the page
            return '<div class="card note">%s: %s</div>' % (E(t), E(str(e)))
    return fallback_card(ctx, cfg)


def card_title(cfg):
    t = cfg.get("title")
    return '<div class="ctitle">%s</div>' % E(t) if t else ""


def tile_card(ctx, cfg):
    eid = cfg.get("entity")
    on = ctx.is_on(eid)
    dom = (eid or ".").split(".")[0]
    state = "" if cfg.get("hide_state") else '<span class="sec">%s</span>' % ctx.state_html(eid)
    # Like HA, a tile's colour shows while the entity is active; sensors always are.
    rgb = color_rgb(cfg.get("color"))
    active = ctx.state(eid) not in ("unavailable", "unknown") and (
        on or dom not in TOGGLE_DOMAINS | {"binary_sensor", "lock", "media_player", "climate", "vacuum"})
    ibox_style = card_style = ""
    if rgb and active:
        r, g, b = rgb
        ibox_style = ' style="color:rgb(%d,%d,%d);background:rgba(%d,%d,%d,.2)"' % (r, g, b, r, g, b)
        card_style = "border-color:rgba(%d,%d,%d,.75);background:rgba(%d,%d,%d,.12)" % (r, g, b, r, g, b)
    icon = '<span class="ibox"%s>%s</span>' % (ibox_style, ctx.icon(eid, cfg.get("icon")))
    text = '<span class="txt"><span class="nm">%s</span>%s</span>' % (E(ctx.name(eid, cfg.get("name"))), state)
    cls = "card tile d-%s%s%s%s" % (dom, " on" if on else "", " vert" if cfg.get("vertical") else "",
                                    " colored" if card_style else "")
    feats = tile_features(ctx, cfg, eid)
    if feats:
        # Controls under the tile; the top row only keeps the light split.
        st = (' style="%s"' % card_style) if card_style else ""
        if dom in PANEL_DOMAINS:
            itap = resolve_tap(ctx, cfg, eid, "icon_tap_action", "toggle")
            row = (wrap_tap(ctx, itap, icon, "ticon") if itap else icon) + \
                '<a class="tbody" href="%s">%s</a>' % (E(ctx.more_href(eid)), text)
        else:
            row = icon + text
        return '<div class="%s has-feat"%s><div class="trow">%s</div>%s</div>' % (cls, st, row, feats)
    if dom in PANEL_DOMAINS and (cfg.get("tap_action") or {}).get("action", "more-info") == "more-info":
        # Like HA: the icon toggles, the rest opens the light's panel.
        itap = resolve_tap(ctx, cfg, eid, "icon_tap_action", "toggle")
        icon_html = wrap_tap(ctx, itap, icon, "ticon") if itap else icon
        body = '<a class="tbody" href="%s">%s</a>' % (E(ctx.more_href(eid)), text)
        st = (' style="%s"' % card_style) if card_style else ""
        return '<div class="%s split"%s>%s%s</div>' % (cls, st, icon_html, body)
    inner = icon + text
    tap = resolve_tap(ctx, cfg, eid)
    if tap is None and (dom in TOGGLE_DOMAINS or dom in RUN_DOMAINS):
        tap = resolve_tap(ctx, cfg, eid, "icon_tap_action", "toggle")
    return wrap_tap(ctx, tap, inner, cls, card_style)


MP_PAUSE, MP_PREVIOUS, MP_NEXT, MP_PLAY = 1, 16, 32, 16384


def tile_features(ctx, cfg, eid):
    """HA tile features that make sense without JavaScript, as rows of buttons."""
    if not eid or ctx.state(eid) == "unavailable":
        return ""
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    sf = int(a.get("supported_features") or 0)
    target = {"entity_id": eid}
    rows = []
    for f in cfg.get("features") or []:
        ftype = f.get("type") if isinstance(f, dict) else None
        if ftype == "media-player-playback":
            btns = []
            if sf & MP_PREVIOUS:
                btns.append(post_button(ctx, {"domain": "media_player", "service": "media_previous_track", "target": target},
                                        ctx.icon(None, "mdi:skip-previous"), "fbtn"))
            if st == "playing" and sf & MP_PAUSE:
                btns.append(post_button(ctx, {"domain": "media_player", "service": "media_pause", "target": target},
                                        ctx.icon(None, "mdi:pause"), "fbtn"))
            elif sf & MP_PLAY:
                btns.append(post_button(ctx, {"domain": "media_player", "service": "media_play", "target": target},
                                        ctx.icon(None, "mdi:play"), "fbtn"))
            if sf & MP_NEXT:
                btns.append(post_button(ctx, {"domain": "media_player", "service": "media_next_track", "target": target},
                                        ctx.icon(None, "mdi:skip-next"), "fbtn"))
            if btns:
                rows.append('<div class="frow">%s</div>' % "".join(btns))
        elif ftype in ("media-player-volume-buttons", "media-player-volume-slider"):
            vol = a.get("volume_level")
            if vol is None:
                continue
            step = float(f.get("step") or 5) / 100.0
            # The server adds the step to the volume at the moment of the tap,
            # so quick repeated taps keep adding up.
            down = {"domain": "media_player", "service": "volume_set", "volume_delta": -step, "target": target}
            up = {"domain": "media_player", "service": "volume_set", "volume_delta": step, "target": target}
            rows.append('<div class="frow">%s<span class="fval">%d%%</span>%s</div>' % (
                post_button(ctx, down, ctx.icon(None, "mdi:volume-minus"), "fbtn"),
                round(float(vol) * 100), post_button(ctx, up, ctx.icon(None, "mdi:volume-plus"), "fbtn")))
    return '<div class="tfeat">%s</div>' % "".join(rows) if rows else ""


def button_card(ctx, cfg):
    eid = cfg.get("entity")
    dom = (eid or ".").split(".")[0]
    default = "toggle" if dom in TOGGLE_DOMAINS or dom in RUN_DOMAINS else "more-info"
    tap = resolve_tap(ctx, cfg, eid, default=default)
    parts = []
    if cfg.get("show_icon", True):
        parts.append('<span class="bicon">%s</span>' % ctx.icon(eid, cfg.get("icon")))
    if cfg.get("show_name", True):
        nm = cfg.get("name") or (ctx.name(eid) if eid else "")
        parts.append('<span class="nm">%s</span>' % E(nm))
    if cfg.get("show_state") and eid:
        parts.append('<span class="sec">%s</span>' % ctx.state_html(eid))
    on = eid and ctx.is_on(eid)
    return wrap_tap(ctx, tap, "".join(parts), "card button d-%s%s" % (dom, " on" if on else ""))


def entity_row(ctx, row, state_color=False):
    if isinstance(row, str):
        row = {"entity": row}
    rtype = row.get("type")
    if rtype == "divider":
        return '<div class="divider"></div>'
    if rtype == "section":
        return '<div class="rsection">%s</div>' % E(row.get("label", ""))
    if rtype == "weblink":
        return '<a class="row" href="%s"><span class="ricon">%s</span><span class="rname">%s</span></a>' % (
            E(row.get("url", "#")), ctx.icon(None, row.get("icon") or "mdi:link"), E(row.get("name", row.get("url", ""))))
    if rtype == "conditional":
        if check_conditions(ctx, row.get("conditions")):
            return entity_row(ctx, row.get("row") or {}, state_color)
        return ""
    if rtype == "buttons":
        return '<div class="row chips">%s</div>' % "".join(badge(ctx, b) for b in row.get("entities") or [])
    if rtype in ("button", "call-service") or (rtype is None and "entity" not in row):
        tap = resolve_tap(ctx, row, row.get("entity"), default="toggle")
        inner = '<span class="ricon">%s</span><span class="rname">%s</span><span class="rstate">%s</span>' % (
            ctx.icon(row.get("entity"), row.get("icon")), E(row.get("name") or ctx.name(row.get("entity"))),
            E(row.get("action_name", "Run")))
        return wrap_tap(ctx, tap, inner, "row")
    eid = row.get("entity")
    dom = (eid or ".").split(".")[0]
    on = ctx.is_on(eid)
    sec = ""
    si = row.get("secondary_info")
    if si == "last-changed" and ctx.st(eid):
        d = parse_dt(ctx.st(eid).get("lc"))
        sec = '<span class="rsec">%s</span>' % ctx.rel_html(d) if d else ""
    elif si == "last-updated" and ctx.st(eid):
        d = parse_dt(ctx.st(eid).get("lu"))
        sec = '<span class="rsec">%s</span>' % ctx.rel_html(d) if d else ""
    elif si == "entity-id":
        sec = '<span class="rsec">%s</span>' % E(eid)
    name = '<span class="rname">%s%s</span>' % (E(ctx.name(eid, row.get("name"))), sec)
    icon_cls = "ricon" + (" on" if on and (state_color or dom in TOGGLE_DOMAINS) else "")
    icon = '<span class="%s">%s</span>' % (icon_cls, ctx.icon(eid, row.get("icon")))
    if dom in TOGGLE_DOMAINS and ctx.state(eid) not in ("unavailable", "unknown") and not row.get("attribute"):
        tap = resolve_tap(ctx, row, eid, default="toggle")
        sw = '<span class="sw%s"><span class="knob"></span></span>' % (" on" if on else "")
        return wrap_tap(ctx, tap, icon + name + sw, "row d-" + dom)
    if dom in RUN_DOMAINS:
        tap = resolve_tap(ctx, row, eid, default="toggle")
        label = row.get("action_name") or RUN_DOMAINS[dom][1]
        return wrap_tap(ctx, tap, icon + name + '<span class="rbtn">%s</span>' % E(label), "row d-" + dom)
    val = ctx.state_html(eid, row.get("attribute"))
    if row.get("attribute") and row.get("suffix"):
        val += " " + E(row["suffix"])
    tap = resolve_tap(ctx, row, eid, default="none") if row.get("tap_action") else None
    return wrap_tap(ctx, tap, icon + name + '<span class="rstate">%s</span>' % val, "row")


def entities_card(ctx, cfg):
    rows = "".join(entity_row(ctx, r, cfg.get("state_color", False)) for r in cfg.get("entities") or [])
    title = cfg.get("title")
    head = ""
    if title:
        head = '<div class="ctitle">%s%s</div>' % (ctx.icon(None, cfg["icon"]) if cfg.get("icon") else "", E(title))
    return '<div class="card entities">%s%s</div>' % (head, rows)


def glance_card(ctx, cfg):
    items = []
    for e in cfg.get("entities") or []:
        if isinstance(e, str):
            e = {"entity": e}
        eid = e.get("entity")
        parts = []
        if cfg.get("show_name", True):
            parts.append('<span class="gname">%s</span>' % E(ctx.name(eid, e.get("name"))))
        if cfg.get("show_icon", True):
            parts.append('<span class="gicon%s">%s</span>' % (" on" if ctx.is_on(eid) and cfg.get("state_color", True) else "", ctx.icon(eid, e.get("icon"))))
        if cfg.get("show_state", True) and e.get("show_state", True):
            parts.append('<span class="gstate">%s</span>' % ctx.state_html(eid))
        tap = resolve_tap(ctx, e, eid, default="none") if e.get("tap_action") or cfg.get("tap_action") else None
        items.append(wrap_tap(ctx, tap, "".join(parts), "gitem"))
    return '<div class="card glance">%s<div class="gwrap">%s</div></div>' % (card_title(cfg), "".join(items))


def sensor_card(ctx, cfg):
    eid = cfg.get("entity")
    return ('<div class="card sensor"><div class="shead"><span class="sname">%s</span>%s</div>'
            '<div class="sval">%s</div></div>') % (E(ctx.name(eid, cfg.get("name"))), ctx.icon(eid, cfg.get("icon")), ctx.state_html(eid))


def entity_card(ctx, cfg):
    eid = cfg.get("entity")
    val = ctx.state_html(eid, cfg.get("attribute"))
    if cfg.get("unit"):
        val += " " + E(cfg["unit"])
    inner = ('<div class="shead"><span class="sname">%s</span>%s</div><div class="sval">%s</div>'
             % (E(ctx.name(eid, cfg.get("name"))), ctx.icon(eid, cfg.get("icon")), val))
    tap = resolve_tap(ctx, cfg, eid, default="none") if cfg.get("tap_action") else None
    return wrap_tap(ctx, tap, inner, "card sensor")


def badge(ctx, b):
    if isinstance(b, str):
        b = {"entity": b}
    eid = b.get("entity")
    if b.get("visibility") and not check_conditions(ctx, b["visibility"]):
        return ""
    parts = []
    if b.get("show_icon", True):
        parts.append(ctx.icon(eid, b.get("icon")))
    if b.get("show_name"):
        parts.append('<span class="bn">%s</span>' % E(ctx.name(eid, b.get("name"))))
    if b.get("show_state", True) and eid:
        parts.append('<span class="bs">%s</span>' % ctx.state_html(eid))
    tap = resolve_tap(ctx, b, eid, default="none") if b.get("tap_action") else None
    return wrap_tap(ctx, tap, "".join(parts), "chip" + (" on" if eid and ctx.is_on(eid) else ""))


def heading_card(ctx, cfg):
    style = cfg.get("heading_style", "title")
    icon = ctx.icon(None, cfg["icon"]) if cfg.get("icon") else ""
    badges = "".join(badge(ctx, b) for b in (cfg.get("badges") or cfg.get("entities") or []))
    tap = resolve_tap(ctx, cfg, None, default="none") if cfg.get("tap_action") else None
    head = wrap_tap(ctx, tap, icon + '<span>%s</span>' % E(cfg.get("heading", "")), "htext")
    return '<div class="card heading %s">%s<div class="hbadges">%s</div></div>' % (E(style), head, badges)


def markdown_card(ctx, cfg):
    content = cfg.get("content", "")
    if "{{" in content or "{%" in content:
        rendered = ctx.d.templates.get(content)
        if rendered is None:
            ctx.need(("template", content))
            rendered = ""
    else:
        rendered = content
    body = ctx.d.markdown(rendered)
    return '<div class="card markdown%s">%s<div class="md">%s</div></div>' % (
        " plain" if cfg.get("text_only") else "", card_title(cfg), body)


def clock_card(ctx, cfg):
    secs = "1" if cfg.get("show_seconds") else "0"
    size = cfg.get("clock_size", "small")
    now = ctx.local(ctx.now)
    t = now.strftime("%H:%M:%S" if secs == "1" else "%H:%M")
    date = "%s %d %s" % (DAYS[now.weekday()], now.day, MONTHS[now.month - 1])
    return ('<div class="card clock size-%s">%s<div class="time" data-clock="%s">%s</div>'
            '<div class="date" data-date="1">%s</div></div>') % (E(size), card_title(cfg), secs, t, date)


def weather_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    parts = []
    if cfg.get("show_current", True):
        unit = a.get("temperature_unit", "")
        extra = []
        if a.get("humidity") is not None:
            extra.append("%s%% humidity" % a["humidity"])
        if a.get("wind_speed") is not None:
            extra.append("%s %s wind" % (a["wind_speed"], a.get("wind_speed_unit", "")))
        parts.append(('<div class="wnow"><span class="wicon">%s</span><span class="wtemp">%s<small>%s</small></span>'
                      '<span class="wcond"><b>%s</b><br>%s</span></div>') % (
            ctx.icon(eid, None, st), E(str(a.get("temperature", "–"))), E(unit),
            E(cfg.get("name") or ctx.tstate(eid)), E(" · ".join(extra))))
    if cfg.get("show_forecast", True):
        ftype = cfg.get("forecast_type", "daily")
        fc = ctx.d.forecasts.get((eid, ftype))
        if fc is None:
            ctx.need(("forecast", eid, ftype))
            fc = []
        items = []
        for f in fc[: int(cfg.get("forecast_slots", 5))]:
            d = parse_dt(f.get("datetime"))
            if not d:
                continue
            d = ctx.local(d)
            label = d.strftime("%H:%M") if ftype == "hourly" else DAYS[d.weekday()]
            lo = f.get("templow")
            items.append(('<div class="fday"><span class="fl">%s</span>%s<span class="fhi">%s°</span>'
                          '<span class="flo">%s</span></div>') % (
                label, ctx.icon(None, "mdi:" + WEATHER_ICONS.get(f.get("condition"), "weather-cloudy")),
                E(str(round(f.get("temperature", 0)))), (E(str(round(lo))) + "°") if lo is not None else "&nbsp;"))
        parts.append('<div class="fc">%s</div>' % "".join(items))
    return '<div class="card weather">%s</div>' % "".join(parts)


def light_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    on = ctx.is_on(eid)
    pct = "%d%%" % round(a["brightness"] / 2.55) if on and a.get("brightness") else ctx.tstate(eid)
    inner = '<span class="lbig">%s</span><span class="lpct">%s</span><span class="nm">%s</span>' % (
        ctx.icon(eid, cfg.get("icon")), E(pct), E(ctx.name(eid, cfg.get("name"))))
    return wrap_tap(ctx, resolve_tap(ctx, cfg, eid, default="toggle"), inner, "card light" + (" on" if on else ""))


def thermostat_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    target = a.get("temperature")
    step = float(a.get("target_temp_step") or 0.5)
    btns = ""
    if target is not None:
        def setp(v):
            return {"domain": "climate", "service": "set_temperature", "data": {"temperature": v}, "target": {"entity_id": eid}}
        btns = '<div class="tbtns">%s<span class="ttarget">%s°</span>%s</div>' % (
            post_button(ctx, setp(round(float(target) - step, 1)), "−", "tbtn"),
            E(str(target)), post_button(ctx, setp(round(float(target) + step, 1)), "+", "tbtn"))
    return ('<div class="card thermo"><div class="ctitle">%s</div><div class="sval">%s°</div>'
            '<div class="sec">%s</div>%s</div>') % (E(ctx.name(eid, cfg.get("name"))),
                                                    E(str(a.get("current_temperature", "–"))), E(ctx.tstate(eid)), btns)


def gauge_card(ctx, cfg):
    eid = cfg.get("entity")
    lo, hi = float(cfg.get("min", 0)), float(cfg.get("max", 100))
    try:
        v = float(ctx.state(eid))
        pct = max(0.0, min(100.0, (v - lo) / (hi - lo) * 100))
    except (TypeError, ValueError, ZeroDivisionError):
        v, pct = None, 0
    color = ""
    sev = cfg.get("severity") or {}
    if v is not None and sev:
        for name in ("red", "yellow", "green"):
            if name in sev and v >= float(sev[name]):
                color = " g-" + name
                break
    return ('<div class="card gauge%s"><div class="ctitle">%s</div><div class="sval">%s</div>'
            '<div class="bar"><span style="width:%.1f%%"></span></div></div>') % (
        color, E(ctx.name(eid, cfg.get("name"))), ctx.state_html(eid), pct)


def alarm_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    btns = ""
    if not a.get("code_arm_required") and not a.get("code_format"):
        acts = ["disarm"] if st.startswith("armed") or st in ("triggered", "arming", "pending") else \
            ["arm_" + s.replace("arm_", "") for s in (cfg.get("states") or ["arm_home", "arm_away"])]
        btns = "".join(post_button(ctx, {"domain": "alarm_control_panel", "service": "alarm_" + s,
                                         "target": {"entity_id": eid}}, E(humanize(s)), "pill") for s in acts)
    return ('<div class="card alarm"><div class="ahead">%s<span><b>%s</b><br>%s</span></div><div class="pills">%s</div></div>'
            % (ctx.icon(eid, None, st), E(ctx.name(eid, cfg.get("name"))), E(ctx.tstate(eid)), btns))


def todo_card(ctx, cfg):
    eid = cfg.get("entity") or "todo.shopping_list"
    items = ctx.d.todos.get(eid)
    ctx.st(eid)  # refresh when the count changes
    if items is None:
        ctx.need(("todo", eid))
        items = []
    open_items = [i for i in items if i.get("status") == "needs_action"]
    done = [i for i in items if i.get("status") == "completed"]
    rows = []
    for i in open_items:
        act = {"domain": "todo", "service": "update_item", "data": {"item": i["uid"], "status": "completed"},
               "target": {"entity_id": eid}}
        due = ""
        if i.get("due"):
            due = '<span class="rsec">%s</span>' % E(str(i["due"])[:16].replace("T", " "))
        rows.append(post_button(ctx, act, '<span class="cbox"></span><span class="rname">%s%s</span>' % (E(i.get("summary", "")), due), "row todo"))
    if not open_items:
        rows.append('<div class="row empty">Nothing on the list</div>')
    foot = ""
    if done and not cfg.get("hide_completed"):
        foot = post_button(ctx, {"domain": "todo", "service": "remove_completed_items", "target": {"entity_id": eid}},
                           "Clear %d done" % len(done), "pill")
    add = ""
    if not cfg.get("hide_create"):
        aid = ctx.action({"domain": "todo", "service": "add_item", "form_field": "item", "target": {"entity_id": eid}})
        add = ('<form method="post" action="/do" class="f addform"><input type="hidden" name="a" value="%s">'
               '<input type="text" name="item" placeholder="Add item" autocomplete="off" autocorrect="off">'
               '<button type="submit" class="addbtn">%s</button></form>') % (aid, ctx.icon(None, "mdi:plus"))
    return '<div class="card todo-card">%s%s%s<div class="tfoot">%s</div></div>' % (
        card_title(cfg), add, "".join(rows), foot)


def media_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    title = a.get("media_title") or ""
    artist = a.get("media_artist") or ""
    st = ctx.state(eid)
    btn = ""
    if st not in ("off", "unavailable", "unknown"):
        btn = post_button(ctx, {"domain": "media_player", "service": "media_play_pause", "target": {"entity_id": eid}},
                          ctx.icon(None, "mdi:pause" if st == "playing" else "mdi:play"), "roundbtn")
    return ('<div class="card media"><div class="mtext"><b>%s</b><br>%s</div>%s</div>'
            % (E(ctx.name(eid, cfg.get("name"))), E(" – ".join(x for x in (title, artist) if x) or ctx.tstate(eid)), btn))


def picture_card(ctx, cfg):
    src = ctx.image(cfg.get("image", ""))
    tap = resolve_tap(ctx, cfg, None, default="none") if cfg.get("tap_action") else None
    return wrap_tap(ctx, tap, '<img src="%s" alt="">' % E(src), "card picture")


def picture_entity_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    img = cfg.get("image") or a.get("entity_picture") or ""
    src = ctx.image(img)
    cap = ""
    if cfg.get("show_name", True) or cfg.get("show_state", True):
        cap = '<span class="pcap">%s%s</span>' % (
            E(ctx.name(eid, cfg.get("name"))) if cfg.get("show_name", True) else "",
            (" · " + ctx.state_html(eid)) if cfg.get("show_state", True) else "")
    tap = resolve_tap(ctx, cfg, eid, default="none") if cfg.get("tap_action") else None
    return wrap_tap(ctx, tap, '<img src="%s" alt="">%s' % (E(src), cap), "card picture")


def picture_glance_card(ctx, cfg):
    img = cfg.get("image") or (ctx.attrs(cfg["camera_image"]).get("entity_picture") if cfg.get("camera_image") else "")
    if not img and cfg.get("entity"):
        img = ctx.attrs(cfg["entity"]).get("entity_picture")
    chips = "".join(badge(ctx, dict(e, show_state=False) if isinstance(e, dict) else {"entity": e, "show_state": False,
                                                                                       "tap_action": {"action": "toggle"}})
                    for e in cfg.get("entities") or [])
    return '<div class="card picture"><img src="%s" alt=""><span class="pcap">%s <span class="pchips">%s</span></span></div>' % (
        E(ctx.image(img or "")), E(cfg.get("title", "")), chips)


def stack_card(ctx, cfg, cls):
    inner = "".join('<div class="si">%s</div>' % h for h in (card_html(ctx, c) for c in cfg.get("cards") or []) if h)
    return '<div class="stack %s">%s%s</div>' % (cls, card_title(cfg), inner)


def grid_card(ctx, cfg):
    cols = int(cfg.get("columns", 3) or 3)
    width = 100.0 / cols
    inner = "".join('<div class="gi" style="width:%.4f%%">%s</div>' % (width, h)
                    for h in (card_html(ctx, c) for c in cfg.get("cards") or []) if h)
    return '<div class="stack grid">%s<div class="gwrap2">%s</div></div>' % (card_title(cfg), inner)


def conditional_card(ctx, cfg):
    if check_conditions(ctx, cfg.get("conditions")):
        return card_html(ctx, cfg.get("card") or {})
    return ""


def entity_filter_card(ctx, cfg):
    sf = cfg.get("state_filter") or []
    keep = []
    for e in cfg.get("entities") or []:
        eid = e if isinstance(e, str) else e.get("entity")
        s = ctx.state(eid)
        ok = True
        if sf:
            ok = False
            for f in sf:
                if isinstance(f, dict):
                    if f.get("operator", "==") == "!=" and s != str(f.get("value")):
                        ok = True
                    elif str(f.get("value")) == s:
                        ok = True
                elif str(f) == s:
                    ok = True
        if cfg.get("conditions"):
            ok = check_conditions(ctx, [dict(c, entity=eid) for c in cfg["conditions"]])
        if ok:
            keep.append(e)
    if not keep and cfg.get("show_empty") is False:
        return ""
    sub = dict(cfg.get("card") or {"type": "entities"})
    sub["entities"] = keep
    return card_html(ctx, sub)


def area_card(ctx, cfg):
    area = cfg.get("area")
    ents = [eid for eid, r in ctx.d.registry.items()
            if ctx.d.entity_area(eid) == area and eid.split(".")[0] in ("light", "switch", "fan")
            and not r.get("hidden_by") and not r.get("entity_category")]
    return entities_card(ctx, {"title": ctx.d.area_names.get(area, area), "entities": sorted(ents)})


def fallback_card(ctx, cfg):
    """Custom or unsupported card: show its entities if it has any."""
    t = cfg.get("type", "?")
    ents = cfg.get("entities")
    if isinstance(ents, list) and ents:
        rows = []
        for e in ents:
            if isinstance(e, str) or (isinstance(e, dict) and "entity" in e):
                rows.append(e)
        if rows:
            return entities_card(ctx, {"title": cfg.get("title") or cfg.get("name"), "entities": rows})
    if isinstance(cfg.get("entity"), str) and "." in cfg["entity"]:
        return tile_card(ctx, {"entity": cfg["entity"], "name": cfg.get("name")})
    if isinstance(cfg.get("cards"), list):
        return stack_card(ctx, cfg, "vertical")
    if cfg.get("area"):
        return area_card(ctx, cfg)
    return '<div class="card note">%s isn\'t available on this screen</div>' % E(t)


CARDS = {
    "tile": tile_card, "button": button_card, "entities": entities_card, "glance": glance_card,
    "sensor": sensor_card, "entity": entity_card, "heading": heading_card, "markdown": markdown_card,
    "clock": clock_card, "weather-forecast": weather_card, "light": light_card, "thermostat": thermostat_card,
    "gauge": gauge_card, "alarm-panel": alarm_card, "todo-list": todo_card,
    "shopping-list": lambda c, cfg: todo_card(c, dict(cfg, entity=cfg.get("entity") or "todo.shopping_list")),
    "media-control": media_card, "picture": picture_card, "picture-entity": picture_entity_card,
    "picture-glance": picture_glance_card,
    "horizontal-stack": lambda c, cfg: stack_card(c, cfg, "horizontal"),
    "vertical-stack": lambda c, cfg: stack_card(c, cfg, "vertical"),
    "grid": grid_card, "conditional": conditional_card, "entity-filter": entity_filter_card,
    "area": area_card,
}


# --------------------------------------------------------------------------
# Views


PANEL_DOMAINS = {"light"}
COLOR_MODES = {"hs", "xy", "rgb", "rgbw", "rgbww"}
WHITE_PRESETS = [(2200, "Candle"), (2700, "Warm"), (3500, "Soft"), (4500, "Neutral"), (5500, "Daylight"), (6500, "Cool")]
DEFAULT_COLORS = [(255, 59, 48), (255, 149, 0), (255, 214, 10), (52, 199, 89), (0, 199, 190),
                  (10, 132, 255), (94, 92, 230), (191, 90, 242), (255, 55, 95)]
BRIGHTNESS_STEPS = [10, 25, 50, 75, 100]


def kelvin_rgb(k):
    """Approximate colour of a white temperature (Tanner Helland's fit)."""
    import math
    t = k / 100.0
    if t <= 66:
        r = 255
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * ((t - 60) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60) ** -0.0755148492)
        b = 255
    return tuple(int(max(0, min(255, v))) for v in (r, g, b))


def favorite_rgb(fav):
    if "rgb_color" in fav or "rgbw_color" in fav or "rgbww_color" in fav:
        return tuple((fav.get("rgb_color") or fav.get("rgbw_color") or fav.get("rgbww_color"))[:3])
    if "color_temp_kelvin" in fav:
        return kelvin_rgb(fav["color_temp_kelvin"])
    if "hs_color" in fav:
        import colorsys
        h, sat = fav["hs_color"]
        return tuple(int(v * 255) for v in colorsys.hsv_to_rgb(h / 360.0, sat / 100.0, 1))
    return (200, 200, 200)


def light_panel(ctx, eid):
    """The tablet's version of HA's light dialog: power, brightness, white and colour."""
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    on = st == "on"
    modes = set(a.get("supported_color_modes") or [])
    target = {"entity_id": eid}

    def turn_on(data):
        return {"domain": "light", "service": "turn_on", "data": data, "target": target}

    parts = []
    head = ('<div class="phead"><span class="ibox">%s</span><span class="ptitle"><b>%s</b><br>%s</span>'
            '<a class="pclose" href="%s">%s</a></div>') % (
        ctx.icon(eid), E(ctx.name(eid)), ctx.state_html(eid), E(ctx.close_href()), ctx.icon(None, "mdi:close"))
    parts.append(head)
    parts.append(post_button(ctx, {"domain": "light", "service": "toggle", "target": target},
                             ctx.icon(None, "mdi:power") + (" Turn off" if on else " Turn on"),
                             "bigbtn" + (" on" if on else "")))
    if modes - {"onoff"}:
        cur = round(a["brightness"] / 2.55) if on and a.get("brightness") else None
        pills = "".join(post_button(ctx, turn_on({"brightness_pct": p}), "%d%%" % p,
                                    "pill" + (" sel" if cur is not None and abs(cur - p) <= 3 else ""))
                        for p in BRIGHTNESS_STEPS)
        parts.append('<div class="plabel">Brightness</div><div class="pills">%s</div>' % pills)
    if "color_temp" in modes:
        lo = a.get("min_color_temp_kelvin") or 2000
        hi = a.get("max_color_temp_kelvin") or 6500
        cur_k = a.get("color_temp_kelvin") if on and a.get("color_mode") == "color_temp" else None
        sw = []
        for k, label in WHITE_PRESETS:
            k = max(lo, min(hi, k))
            r, g, b = kelvin_rgb(k)
            sel = " sel" if cur_k and abs(cur_k - k) < 250 else ""
            sw.append(post_button(ctx, turn_on({"color_temp_kelvin": k}),
                                  '<span class="dot" style="background:rgb(%d,%d,%d)"></span><span class="sl">%s</span>' % (r, g, b, label),
                                  "swatch" + sel))
        parts.append('<div class="plabel">White</div><div class="swatches">%s</div>' % "".join(sw))
    if modes & COLOR_MODES:
        favs = ((ctx.reg(eid).get("options") or {}).get("light") or {}).get("favorite_colors")
        items = []
        if favs:
            for fav in favs:
                if isinstance(fav, dict) and fav:
                    items.append((favorite_rgb(fav), fav))
        else:
            items = [(c, {"rgb_color": list(c)}) for c in DEFAULT_COLORS]
        sw = "".join(post_button(ctx, turn_on(data), '<span class="dot" style="background:rgb(%d,%d,%d)"></span>' % rgb, "swatch")
                     for rgb, data in items)
        parts.append('<div class="plabel">Colour</div><div class="swatches">%s</div>' % sw)
    return ('<div class="overlay"><a class="scrim" href="%s"></a><div class="pcard">%s</div></div>'
            % (E(ctx.close_href()), "".join(parts)))


def card_columns(cfg):
    go = cfg.get("grid_options") or {}
    c = go.get("columns")
    if c is None and (cfg.get("layout_options") or {}).get("grid_columns"):
        c = cfg["layout_options"]["grid_columns"]
        c = "full" if c == "full" else int(c) * 3
    if c is None:
        c = DEFAULT_COLUMNS.get(cfg.get("type"), 12)
    if c == "full":
        return 12
    try:
        return max(1, min(12, int(c)))
    except (TypeError, ValueError):
        return 12


def render_view(ctx, view, vid, more=None):
    """Return (layout_html, {card_id: inner_html}, css). `more` opens an entity's panel."""
    cards = {}

    def slot(cid, cfg, width_cls):
        inner = card_html(ctx, cfg)
        cards[cid] = inner
        hidden = "" if inner else " hidden"
        return '<div class="cw %s%s" id="%s" data-h="%s">%s</div>' % (width_cls, hidden, cid, h12(inner), inner)

    vtype = view.get("type") or ("sections" if view.get("sections") else "masonry")
    out = []
    css = ""
    badges = view.get("badges") or []
    if badges:
        out.append(slot("vb", {"type": "heading", "heading": "", "badges": badges}, "w12"))
    if vtype == "sections":
        secs = [s for s in view.get("sections") or []]
        maxc = int(view.get("max_columns", 4) or 4)
        n = max(1, len(secs))
        rules = []
        for bp, cols in ((0, 1), (600, 2), (900, 3), (1250, 4)):
            k = max(1, min(cols, maxc, n))
            r = ".sec1{width:%.4f%%}.sec2{width:%.4f%%}.sec3{width:%.4f%%}" % (
                100.0 / k, min(100.0, 200.0 / k), min(100.0, 300.0 / k))
            rules.append(r if bp == 0 else "@media (min-width:%dpx){%s}" % (bp, r))
        css = "".join(rules)
        for si, sec in enumerate(secs):
            if sec.get("visibility") and not check_conditions(ctx, sec["visibility"]):
                continue
            span = max(1, min(3, int(sec.get("column_span", 1) or 1)))
            inner = []
            sec_cards = list(sec.get("cards") or [])
            if sec.get("title") and sec.get("type") != "grid":
                sec_cards.insert(0, {"type": "heading", "heading": sec["title"]})
            for ci, c in enumerate(sec_cards):
                inner.append(slot("c%s_%d_%d" % (vid, si, ci), c, "w%d" % card_columns(c)))
            out.append('<div class="section sec%d"><div class="cards">%s</div></div>' % (span, "".join(inner)))
        layout = '<div class="sections">%s</div>' % "".join(out)
    elif vtype == "panel":
        c = (view.get("cards") or [{}])[0]
        layout = '<div class="panel">%s</div>' % slot("c%s_p" % vid, c, "w12")
    else:
        for ci, c in enumerate(view.get("cards") or []):
            out.append(slot("c%s_%d" % (vid, ci), c, "m"))
        layout = '<div class="masonry">%s</div>' % "".join(out)
    # Only entities that are on this view get a panel.
    if more and more in ctx.used and more.split(".")[0] in PANEL_DOMAINS:
        panel = light_panel(ctx, more)
        cards["more"] = panel
        layout += '<div id="more" data-h="%s">%s</div>' % (h12(panel), panel)
    return layout, cards, css


def view_path(view, idx):
    return str(view.get("path") or idx)


def find_view(views, v):
    for i, view in enumerate(views):
        if v in (str(view.get("path")), str(i)):
            return i, view
    return 0, views[0] if views else {}


def render_tabs(ctx, dash, views, cur):
    tabs = []
    for i, view in enumerate(views):
        if view.get("subview") or (view.get("visible") is False):
            continue
        label = E(view.get("title") or "")
        ic = ctx.icon(None, view["icon"]) if view.get("icon") else ""
        cls = "tab sel" if i == cur else "tab"
        tabs.append('<a class="%s" href="/?d=%s&amp;v=%s">%s<span>%s</span></a>' % (
            cls, E(dash), E(view_path(view, i)), ic, label if (label or not ic) else ""))
    if len(tabs) < 2:
        tabs = []
    back = ""
    view = views[cur] if views else {}
    if view.get("subview"):
        bp = view.get("back_path")
        href = nav_href(ctx, bp) if bp else "/?d=%s" % dash
        back = '<a class="tab back" href="%s">%s<span>Back</span></a>' % (E(href), ctx.icon(None, "mdi:arrow-left"))
    if not tabs and not back:
        return ""
    return '<nav class="tabs">%s%s</nav>' % (back, "".join(tabs))
