"""Sample data for the demo site: a made-up home, its states and a dashboard.

Nothing here comes from a real installation. Times are relative to the
moment the demo is built, so "5 minutes ago" stays true. build_demo.py
feeds this to the app's own renderer.
"""
import math
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone.utc)
ALL_FEATURES = 0xFFFFFF  # every optional feature, so all controls show


def ago(minutes=0, hours=0, days=0):
    return (NOW - timedelta(minutes=minutes, hours=hours, days=days)).isoformat()


def later(minutes=0, hours=0, days=0):
    return (NOW + timedelta(minutes=minutes, hours=hours, days=days)).isoformat()


def s(state, name, changed=30, **attrs):
    attrs["friendly_name"] = name
    return {"state": str(state), "attributes": attrs, "lc": ago(minutes=changed), "lu": ago(minutes=changed)}


TEMP = {"unit_of_measurement": "°C", "device_class": "temperature", "state_class": "measurement"}
PCT = {"unit_of_measurement": "%"}
BATTERY = {"unit_of_measurement": "%", "device_class": "battery"}

STATES = {
    # weather and climate
    "weather.home": s("partlycloudy", "Home", temperature=13.8, humidity=62, wind_speed=11.2,
                      temperature_unit="°C", wind_speed_unit="km/h"),
    "sensor.living_room_temperature": s(21.4, "Living room temperature", 12, **TEMP),
    "sensor.bedroom_temperature": s(19.2, "Bedroom temperature", 18, **TEMP),
    "sensor.outdoor_temperature": s(13.8, "Outdoor temperature", 4, **TEMP),
    "sensor.living_room_humidity": s(48, "Living room humidity", 9, device_class="humidity", **PCT),
    "climate.heat_pump": s("heat", "Heat pump", 300, current_temperature=21.4, temperature=21.5, target_temp_step=0.5,
                           min_temp=16, max_temp=28, hvac_modes=["off", "heat", "cool", "auto"], hvac_action="heating",
                           fan_modes=["auto", "low", "medium", "high"], fan_mode="auto", supported_features=ALL_FEATURES),

    # lights and switches
    "light.kitchen": s("on", "Kitchen", 25, brightness=178, color_mode="color_temp", color_temp_kelvin=3000,
                       min_color_temp_kelvin=2200, max_color_temp_kelvin=6500,
                       supported_color_modes=["color_temp", "hs"], supported_features=ALL_FEATURES),
    "light.living_room": s("on", "Living room", 70, brightness=96, color_mode="hs", hs_color=[32, 60],
                           rgb_color=[255, 178, 102], min_color_temp_kelvin=2200, max_color_temp_kelvin=6500,
                           supported_color_modes=["color_temp", "hs"], supported_features=ALL_FEATURES),
    "light.dining_table": s("off", "Dining table", 140, supported_color_modes=["brightness"]),
    "light.hallway": s("off", "Hallway", 55, supported_color_modes=["brightness"]),
    "light.bedroom": s("off", "Bedroom", 600, supported_color_modes=["color_temp"],
                       min_color_temp_kelvin=2200, max_color_temp_kelvin=6500),
    "light.garden": s("off", "Garden", 900, supported_color_modes=["onoff"]),
    "switch.coffee_machine": s("on", "Coffee machine", 15),
    "switch.washing_machine_power": s("off", "Washing machine power", 400),
    "switch.dishwasher_power": s("on", "Dishwasher power", 70),
    "fan.bedroom_fan": s("on", "Bedroom fan", 35, percentage=50, percentage_step=25,
                         preset_modes=["auto", "sleep"], supported_features=ALL_FEATURES),
    "cover.living_room_blinds": s("open", "Living room blinds", 200, current_position=70, supported_features=15),
    "lock.front_door": s("locked", "Front door lock", 50, supported_features=1),

    # scenes and scripts
    "scene.relax": s("2026-01-01T18:00:00+00:00", "Relax", 300, icon="mdi:sofa"),
    "scene.movie_night": s("2026-01-01T20:00:00+00:00", "Movie night", 900, icon="mdi:movie-open"),
    "scene.good_night": s("2026-01-01T23:00:00+00:00", "Good night", 1300, icon="mdi:weather-night"),
    "script.good_morning": s("off", "Good morning", 600, icon="mdi:weather-sunset-up"),

    # energy
    "sensor.power_now": s(1240, "Power now", 1, unit_of_measurement="W", device_class="power", state_class="measurement"),
    "sensor.electricity_price": s(0.24, "Electricity price", 20, unit_of_measurement="€/kWh", icon="mdi:flash"),
    "sensor.energy_today": s(8.6, "Energy today", 1, unit_of_measurement="kWh", device_class="energy",
                             state_class="total_increasing"),
    "sensor.solar_power": s(860, "Solar power", 1, unit_of_measurement="W", device_class="power"),

    # media
    "media_player.kitchen_speaker": s("playing", "Kitchen speaker", 12, media_title="Morning Jazz",
                                      media_artist="Demo Radio", media_album_name="Live",
                                      entity_picture="/local/demo/album.svg", volume_level=0.3,
                                      supported_features=ALL_FEATURES, source_list=["Radio", "TV", "AirPlay"],
                                      source="Radio"),

    # people and presence
    "person.alex": s("home", "Alex", 180),
    "person.sam": s("not_home", "Sam", 240),
    "sun.sun": s("above_horizon", "Sun", 300),
    "binary_sensor.front_door": s("off", "Front door", 22, device_class="door"),
    "binary_sensor.back_door": s("off", "Back door", 400, device_class="door"),
    "binary_sensor.hallway_motion": s("on", "Hallway motion", 2, device_class="motion"),
    "binary_sensor.garden_motion": s("off", "Garden motion", 45, device_class="motion"),
    "binary_sensor.front_door_person": s("off", "Front door person", 60, device_class="occupancy"),
    "binary_sensor.driveway_motion": s("off", "Driveway motion", 33, device_class="motion"),
    "binary_sensor.window_bedroom": s("on", "Bedroom window", 95, device_class="window"),

    # lists and calendars
    "todo.shopping_list": s(3, "Shopping list", 60),
    "calendar.family": s("off", "Family", 60),
    "calendar.bins": s("off", "Bins", 60),

    # appliances
    "sensor.dishwasher_status": s("Washing", "Dishwasher", 70, icon="mdi:dishwasher"),
    "sensor.dishwasher_progress": s(45, "Dishwasher progress", 3, **PCT),
    "sensor.dishwasher_finish": s(later(minutes=52), "Dishwasher done", 70, device_class="timestamp"),
    "select.dishwasher_program": s("Eco 50°C", "Dishwasher program", 70,
                                   options=["Eco 50°C", "Auto", "Intensive 70°C", "Quick 45°C", "Pre-rinse"]),
    "sensor.washing_machine_status": s("Idle", "Washing machine", 400, icon="mdi:washing-machine"),
    "vacuum.robot_vacuum": s("docked", "Robot vacuum", 180, supported_features=ALL_FEATURES),
    "sensor.robot_vacuum_battery": s(100, "Robot vacuum battery", 60, **BATTERY),
    "sensor.robot_vacuum_last_clean": s(54, "Last clean", 180, unit_of_measurement="m²", icon="mdi:texture-box"),
    "select.robot_vacuum_mode": s("Vacuum", "Cleaning mode", 900, options=["Vacuum", "Mop", "Vacuum and mop"]),
    "select.robot_vacuum_suction": s("Standard", "Suction", 900, options=["Quiet", "Standard", "Turbo", "Max"]),
    "alarm_control_panel.home": s("armed_home", "Home alarm", 300, supported_features=63, code_arm_required=False),
    "update.home_assistant_core": s("off", "Home Assistant Core", 3000, installed_version="2026.12.0",
                                    latest_version="2026.12.0", supported_features=ALL_FEATURES),
    "input_number.target_humidity": s(45, "Target humidity", 900, min=30, max=70, step=5, mode="slider",
                                      unit_of_measurement="%"),
    "counter.coffees_today": s(3, "Coffees today", 50, step=1, minimum=0, icon="mdi:coffee"),

    # batteries
    "sensor.front_door_camera_battery": s(88, "Front door camera", 120, **BATTERY),
    "sensor.driveway_camera_battery": s(67, "Driveway camera", 120, **BATTERY),
    "sensor.garden_camera_battery": s(41, "Garden camera", 120, **BATTERY),
    "sensor.hallway_motion_battery": s(18, "Hallway sensor", 500, **BATTERY),
    "sensor.remote_battery": s(4, "TV remote", 900, **BATTERY),
    "sensor.tablet_battery": s(74, "Kitchen tablet", 20, **BATTERY),

    # cameras
    "camera.front_door": s("idle", "Front door", 10),
    "camera.driveway": s("idle", "Driveway", 10),
    "camera.garden": s("idle", "Garden", 10),
}

# Areas, for the area card.
AREAS = {"living_room": "Living room", "kitchen": "Kitchen", "bedroom": "Bedroom"}
REGISTRY = {
    "light.living_room": {"area_id": "living_room"},
    "cover.living_room_blinds": {"area_id": "living_room"},
    "switch.coffee_machine": {"area_id": "kitchen"},
    "light.kitchen": {"area_id": "kitchen"},
    "light.dining_table": {"area_id": "kitchen"},
    "light.bedroom": {"area_id": "bedroom"},
    "fan.bedroom_fan": {"area_id": "bedroom"},
}

# Pictures served for cameras and /local/ paths (files in tools/demo/images).
CAMERA_IMAGES = {"camera.front_door": "front_door.svg", "camera.driveway": "driveway.svg",
                 "camera.garden": "garden.svg"}

TODOS = {"todo.shopping_list": [
    {"uid": "1", "summary": "Milk", "status": "needs_action"},
    {"uid": "2", "summary": "Bread", "status": "needs_action"},
    {"uid": "3", "summary": "Coffee beans", "status": "needs_action"},
    {"uid": "4", "summary": "Apples", "status": "completed"},
]}


def _day(d):
    return (NOW + timedelta(days=d)).date().isoformat()


def forecast(kind):
    if kind == "hourly":
        conds = ["partlycloudy", "partlycloudy", "cloudy", "rainy", "rainy", "cloudy", "partlycloudy", "sunny"]
        return [{"datetime": later(hours=h + 1), "condition": conds[h % len(conds)],
                 "temperature": round(14 - h * 0.4, 1)} for h in range(12)]
    conds = ["partlycloudy", "rainy", "cloudy", "sunny", "sunny", "partlycloudy", "pouring"]
    return [{"datetime": later(days=d), "condition": conds[d], "temperature": [15, 12, 13, 17, 18, 16, 11][d],
             "templow": [7, 6, 8, 9, 10, 9, 6][d]} for d in range(7)]


def calendar_events():
    def at(days, hour, minute=0):
        t = (NOW + timedelta(days=days)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        return t.isoformat()
    return [
        {"calendar": "calendar.family", "summary": "Football practice", "start": {"dateTime": at(0, 17)},
         "end": {"dateTime": at(0, 18, 30)}},
        {"calendar": "calendar.family", "summary": "Dinner with friends", "start": {"dateTime": at(1, 19)},
         "end": {"dateTime": at(1, 22)}},
        {"calendar": "calendar.bins", "summary": "Paper and plastic", "start": {"date": _day(2)},
         "end": {"date": _day(3)}},
        {"calendar": "calendar.family", "summary": "Dentist", "start": {"dateTime": at(3, 9, 30)},
         "end": {"dateTime": at(3, 10)}},
        {"calendar": "calendar.bins", "summary": "General waste", "start": {"date": _day(6)},
         "end": {"date": _day(7)}},
        {"calendar": "calendar.family", "summary": "School trip", "start": {"date": _day(8)},
         "end": {"date": _day(9)}},
    ]


def history(eid, hours):
    """Made-up history: smooth curves for numbers, a few switches for on/off."""
    t1 = NOW.timestamp()
    t0 = t1 - hours * 3600
    st = STATES.get(eid, {}).get("state")
    try:
        base = float(st)
    except (TypeError, ValueError):
        base = None
    if base is not None:
        amp = max(1.0, abs(base) * 0.08)
        n = 96
        phase = sum(map(ord, eid)) % 10
        return [(t0 + (t1 - t0) * i / n,
                 "%.2f" % (base + amp * math.sin(i / n * 2 * math.pi * hours / 24 + phase) - amp * 0.3 * math.cos(i / 7.0)))
                for i in range(n + 1)]
    on, off = ("on", "off") if st in ("on", "off") else (st or "on", "off")
    rows, t, cur = [], t0, off
    step = (t1 - t0) / 9
    while t < t1:
        rows.append((t, cur))
        cur = on if cur == off else off
        t += step * (0.6 + (len(rows) % 3) * 0.4)
    rows.append((t1, st or off))
    return rows


def statistics(sid, period, days, types):
    unit_day = period in ("day", "week", "month")
    step = 86400 if unit_day else 3600
    n = int(days) if unit_day else int(days * 24)
    end = NOW.replace(minute=0, second=0, microsecond=0)
    if unit_day:
        end = end.replace(hour=0)
    rows = []
    for i in range(n):
        start = end - timedelta(seconds=step * (n - i))
        v = 9 + 3 * math.sin(i * 1.3) + (i % 4)
        rows.append({"start": start.timestamp() * 1000, "change": round(v, 2), "mean": round(v, 2),
                     "min": round(v - 2, 2), "max": round(v + 2, 2), "sum": round(v * (i + 1), 2)})
    return {sid: rows}


def logbook(eids):
    msgs = {
        "binary_sensor.front_door": [(22, "on"), (24, "off")],
        "light.kitchen": [(25, "on"), (190, "off")],
        "binary_sensor.hallway_motion": [(2, "on"), (8, "off")],
        "lock.front_door": [(50, "locked"), (56, "unlocked")],
    }
    rows = []
    for eid in eids:
        for minutes, state in msgs.get(eid, [(30, STATES.get(eid, {}).get("state", "on"))]):
            rows.append({"entity_id": eid, "state": state, "when": NOW.timestamp() - minutes * 60})
    return rows


# --------------------------------------------------------------------------
# The demo dashboard: what someone would build in Home Assistant.

def tile(entity, name=None, cols=6, **kw):
    c = {"type": "tile", "entity": entity}
    if name:
        c["name"] = name
    if cols != 6:
        c["grid_options"] = {"columns": cols}
    c.update(kw)
    return c


def heading(text, icon=None, badges=None):
    h = {"type": "heading", "heading": text}
    if icon:
        h["icon"] = icon
    if badges:
        h["badges"] = [{"type": "entity", "entity": b, "show_state": True, "show_icon": True} for b in badges]
    return h


def button(entity, name=None):
    c = {"type": "button", "entity": entity, "show_state": False, "grid_options": {"columns": 3}}
    if name:
        c["name"] = name
    return c


SEVERITY = {"green": 50, "yellow": 25, "red": 0}

HOME = {"title": "Home", "path": "home", "icon": "mdi:home", "type": "sections", "max_columns": 3, "sections": [
    {"type": "grid", "cards": [
        {"type": "clock", "clock_size": "large"},
        {"type": "weather-forecast", "entity": "weather.home", "forecast_type": "daily", "show_current": True,
         "show_forecast": True},
        tile("sensor.living_room_temperature", "Inside"),
        tile("sensor.living_room_humidity", "Humidity"),
        heading("Speaker", "mdi:speaker"),
        tile("media_player.kitchen_speaker", "Kitchen speaker", 12, features=[
            {"type": "media-player-playback"}, {"type": "media-player-volume-buttons", "step": 5}],
            features_position="bottom"),
    ]},
    {"type": "grid", "cards": [
        heading("Lights", "mdi:lightbulb-group"),
        tile("light.kitchen", "Kitchen"),
        tile("light.living_room", "Living room"),
        tile("light.dining_table", "Dining table"),
        tile("light.hallway", "Hallway"),
        heading("Scenes", "mdi:palette"),
        button("scene.relax"), button("scene.movie_night", "Movie"), button("scene.good_night", "Night"),
        button("script.good_morning", "Morning"),
        heading("Shopping list", "mdi:cart"),
        {"type": "todo-list", "entity": "todo.shopping_list"},
    ]},
    {"type": "grid", "cards": [
        heading("Energy", "mdi:lightning-bolt", ["sensor.solar_power"]),
        {"type": "gauge", "entity": "sensor.power_now", "name": "Power now", "min": 0, "max": 5000,
         "severity": {"green": 0, "yellow": 2500, "red": 4000}},
        tile("sensor.electricity_price", "Price now", color="green"),
        {"type": "markdown", "content": "Cheapest in the next 12 hours: **03:00** (0.17 €/kWh)\n\n"
                                        "| Time | €/kWh |\n|---|---:|\n| 22:00 | 0.22 |\n| 23:00 | 0.20 |\n"
                                        "| 00:00 | 0.19 |\n| 03:00 | 0.17 |"},
        heading("Climate", "mdi:thermostat"),
        {"type": "thermostat", "entity": "climate.heat_pump"},
        heading("Coming up", "mdi:calendar"),
        {"type": "calendar", "entities": ["calendar.family", "calendar.bins"]},
    ]},
]}

HOUSEHOLD = {"title": "Household", "path": "household", "icon": "mdi:washing-machine", "type": "sections",
             "max_columns": 3, "sections": [
    {"type": "grid", "cards": [
        heading("Dishwasher", "mdi:dishwasher"),
        tile("sensor.dishwasher_status", "Status", icon="mdi:dishwasher"),
        tile("switch.dishwasher_power", "Power"),
        {"type": "gauge", "entity": "sensor.dishwasher_progress", "name": "Progress", "grid_options": {"columns": 6}},
        tile("sensor.dishwasher_finish", "Done", icon="mdi:timer-check-outline"),
        tile("select.dishwasher_program", "Program", 12, features=[{"type": "select-options"}],
             features_position="bottom"),
    ]},
    {"type": "grid", "cards": [
        heading("Robot vacuum", "mdi:robot-vacuum", ["sensor.robot_vacuum_battery"]),
        tile("vacuum.robot_vacuum", "Vacuum", 12, features=[
            {"type": "vacuum-commands", "commands": ["start_pause", "stop", "return_home", "locate"]}],
            features_position="bottom"),
        tile("sensor.robot_vacuum_last_clean", "Last clean"),
        tile("sensor.washing_machine_status", "Washing machine"),
        tile("select.robot_vacuum_mode", "Mode", 12, features=[{"type": "select-options"}], features_position="bottom"),
    ]},
    {"type": "grid", "cards": [
        heading("Home", "mdi:home-account", ["person.alex", "person.sam"]),
        tile("alarm_control_panel.home", "Alarm", 12, features=[
            {"type": "alarm-modes", "modes": ["armed_home", "armed_away", "disarmed"]}], features_position="bottom"),
        tile("lock.front_door", "Front door", 12, features=[{"type": "lock-commands"}], features_position="bottom"),
        tile("binary_sensor.window_bedroom", "Bedroom window"),
        tile("update.home_assistant_core", "Updates"),
    ]},
    {"type": "grid", "column_span": 3, "cards": [heading("Batteries", "mdi:battery-heart-variant")] + [
        {"type": "gauge", "entity": e, "min": 0, "max": 100, "severity": SEVERITY, "grid_options": {"columns": 2}}
        for e in ["sensor.front_door_camera_battery", "sensor.driveway_camera_battery", "sensor.garden_camera_battery",
                  "sensor.hallway_motion_battery", "sensor.remote_battery", "sensor.tablet_battery"]]},
]}

FLOOR_ELEMENTS = [
    {"type": "state-icon", "entity": "light.kitchen", "style": {"left": "27%", "top": "30%"}},
    {"type": "state-icon", "entity": "light.living_room", "style": {"left": "70%", "top": "34%"}},
    {"type": "state-icon", "entity": "light.dining_table", "style": {"left": "27%", "top": "70%"}},
    {"type": "state-icon", "entity": "light.bedroom", "style": {"left": "70%", "top": "76%"}},
    {"type": "state-icon", "entity": "binary_sensor.front_door", "style": {"left": "49%", "top": "94%"}},
    {"type": "state-icon", "entity": "binary_sensor.hallway_motion", "style": {"left": "49%", "top": "70%"}},
    {"type": "state-badge", "entity": "sensor.living_room_temperature", "style": {"left": "84%", "top": "16%"}},
    {"type": "state-label", "entity": "sensor.bedroom_temperature",
     "style": {"left": "84%", "top": "88%", "color": "#e8eaed", "font-size": "13px"}},
]

CAMERAS = {"title": "Cameras", "path": "cameras", "icon": "mdi:cctv", "type": "sections", "max_columns": 3,
           "sections": [
    {"type": "grid", "cards": [
        heading("Floor plan", "mdi:floor-plan"),
        {"type": "picture-elements", "image": "/local/demo/floorplan.svg", "elements": FLOOR_ELEMENTS},
        {"type": "alarm-panel", "entity": "alarm_control_panel.home", "states": ["arm_home", "arm_away"]},
    ]},
    {"type": "grid", "column_span": 2, "cards": [heading("Cameras", "mdi:cctv")] + [
        {"type": "picture-glance", "title": name, "camera_image": cam, "camera_view": "auto",
         "entities": ents, "grid_options": {"columns": 6}}
        for cam, name, ents in [
            ("camera.front_door", "Front door", ["binary_sensor.front_door_person",
                                                 {"entity": "sensor.front_door_camera_battery", "show_state": True}]),
            ("camera.driveway", "Driveway", ["binary_sensor.driveway_motion",
                                             {"entity": "sensor.driveway_camera_battery", "show_state": True}]),
            ("camera.garden", "Garden", ["binary_sensor.garden_motion",
                                         {"entity": "sensor.garden_camera_battery", "show_state": True}]),
        ]] + [{"type": "picture-entity", "entity": "camera.front_door", "name": "Picture entity card",
               "grid_options": {"columns": 6}}]},
]}

GRAPHS = {"title": "Graphs", "path": "graphs", "icon": "mdi:chart-line", "type": "sections", "max_columns": 3,
          "sections": [
    {"type": "grid", "cards": [
        heading("History", "mdi:chart-line"),
        {"type": "history-graph", "title": "Temperatures", "hours_to_show": 24,
         "entities": ["sensor.living_room_temperature", "sensor.bedroom_temperature", "sensor.outdoor_temperature"]},
        {"type": "history-graph", "title": "Doors and lights", "hours_to_show": 12,
         "entities": ["binary_sensor.front_door", "light.kitchen", "binary_sensor.hallway_motion"]},
    ]},
    {"type": "grid", "cards": [
        heading("Energy", "mdi:lightning-bolt"),
        {"type": "statistics-graph", "title": "Energy per day", "entities": ["sensor.energy_today"],
         "stat_types": ["change"], "chart_type": "bar", "period": "day", "days_to_show": 14},
        {"type": "statistic", "entity": "sensor.energy_today", "name": "Used today", "stat_type": "change",
         "period": {"calendar": {"period": "day"}}, "grid_options": {"columns": 6}},
        {"type": "sensor", "entity": "sensor.power_now", "name": "Power", "graph": "line", "hours_to_show": 24,
         "grid_options": {"columns": 6}},
        {"type": "gauge", "entity": "sensor.living_room_humidity", "name": "Humidity", "needle": True,
         "segments": [{"from": 0, "color": "#e53935"}, {"from": 35, "color": "#43a047"},
                      {"from": 60, "color": "#f9a825"}], "grid_options": {"columns": 6}},
        {"type": "sensor", "entity": "sensor.living_room_temperature", "name": "Inside", "graph": "line",
         "grid_options": {"columns": 6}},
    ]},
    {"type": "grid", "cards": [
        heading("Logbook", "mdi:format-list-bulleted"),
        {"type": "logbook", "hours_to_show": 24, "entities": ["binary_sensor.front_door", "light.kitchen",
                                                            "binary_sensor.hallway_motion", "lock.front_door"]},
        {"type": "calendar", "title": "Calendar", "entities": ["calendar.family", "calendar.bins"]},
    ]},
]}

TOUR = {"title": "All cards", "path": "cards", "icon": "mdi:view-dashboard-variant", "type": "sections",
        "max_columns": 3, "sections": [
    {"type": "grid", "cards": [
        heading("Tile features", "mdi:tune"),
        tile("light.kitchen", "Brightness", 12, features=[{"type": "light-brightness"}], features_position="bottom"),
        tile("light.living_room", "Colour temperature", 12, features=[{"type": "light-color-temp"}],
             features_position="bottom"),
        tile("cover.living_room_blinds", "Blinds", 12, features=[{"type": "cover-open-close"},
                                                                 {"type": "cover-position"}],
             features_position="bottom"),
        tile("fan.bedroom_fan", "Fan", 12, features=[{"type": "fan-speed"}], features_position="bottom"),
        tile("climate.heat_pump", "Heat pump", 12, features=[
            {"type": "climate-hvac-modes", "hvac_modes": ["off", "heat", "cool", "auto"]},
            {"type": "target-temperature"}], features_position="bottom"),
        tile("input_number.target_humidity", "Target humidity", 12, features=[{"type": "numeric-input"}],
             features_position="bottom"),
        tile("counter.coffees_today", "Coffees", 12, features=[{"type": "counter-actions",
                                                                "actions": ["decrement", "increment", "reset"]}],
             features_position="bottom"),
    ]},
    {"type": "grid", "cards": [
        heading("Lists", "mdi:format-list-bulleted", ["sensor.outdoor_temperature", "person.alex"]),
        {"type": "entities", "title": "Entities", "entities": [
            "light.hallway", "switch.coffee_machine",
            {"entity": "binary_sensor.front_door", "secondary_info": "last-changed"},
            {"type": "section", "label": "More rows"},
            {"entity": "weather.home", "type": "attribute", "attribute": "temperature", "name": "Outside",
             "suffix": " °C"},
            "scene.relax", "script.good_morning", "select.robot_vacuum_suction", "lock.front_door",
            {"type": "divider"},
            {"type": "weblink", "name": "Project on GitHub",
             "url": "https://github.com/balexandre/ha-old-tablet-dashboard-support", "icon": "mdi:github"},
        ]},
        {"type": "glance", "title": "Glance", "columns": 4, "entities": [
            "light.kitchen", "light.living_room", "binary_sensor.front_door", "binary_sensor.hallway_motion",
            "person.alex", "person.sam", "sensor.outdoor_temperature", "lock.front_door"]},
        {"type": "entity-filter", "card": {"type": "entities", "title": "Entity filter: lights that are on"},
         "state_filter": ["on"], "entities": ["light.kitchen", "light.living_room", "light.dining_table",
                                              "light.hallway", "light.bedroom", "light.garden"]},
        {"type": "area", "area": "kitchen"},
    ]},
    {"type": "grid", "cards": [
        heading("Everything else", "mdi:shape"),
        {"type": "clock", "clock_style": "analog", "show_seconds": True, "grid_options": {"columns": 6}},
        {"type": "entity", "entity": "sensor.outdoor_temperature", "name": "Entity card",
         "grid_options": {"columns": 6}},
        {"type": "light", "entity": "light.living_room", "grid_options": {"columns": 6}},
        {"type": "button", "entity": "switch.coffee_machine", "name": "Coffee", "grid_options": {"columns": 6}},
        {"type": "media-control", "entity": "media_player.kitchen_speaker"},
        {"type": "markdown", "content": "### Markdown\n<ha-alert alert-type=\"info\">Alerts, tables and "
                                        "<font color=\"#43a047\">colours</font> work.</ha-alert>\n\n"
                                        "- Rendered on the server\n- No JavaScript needed"},
        {"type": "horizontal-stack", "cards": [button("light.kitchen", "Kitchen"),
                                               button("light.living_room", "Living"),
                                               button("light.hallway", "Hall")]},
        {"type": "conditional", "conditions": [{"condition": "state", "entity": "sun.sun",
                                                "state": "above_horizon"}],
         "card": {"type": "markdown", "content": "Conditional card: shown because the sun is up."}},
        {"type": "iframe", "url": "https://www.home-assistant.io", "aspect_ratio": "60%", "title": "Webpage"},
    ]},
]}

MASONRY = {"title": "Masonry", "path": "masonry", "icon": "mdi:view-quilt", "cards": [
    tile("light.kitchen"), {"type": "weather-forecast", "entity": "weather.home", "show_forecast": False},
    {"type": "entities", "entities": ["sensor.living_room_temperature", "sensor.living_room_humidity",
                                      "sensor.power_now"]},
    {"type": "glance", "entities": ["light.kitchen", "light.hallway", "binary_sensor.front_door"]},
    tile("lock.front_door"), {"type": "clock"},
]}

DASHBOARD = {"title": "Demo home", "views": [HOME, HOUSEHOLD, CAMERAS, GRAPHS, TOUR, MASONRY]}
