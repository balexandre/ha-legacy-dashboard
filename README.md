# Legacy Dashboard for Home Assistant

Turn an old iPad or Android tablet into a Home Assistant wall or kitchen display.

The current Home Assistant frontend needs a modern browser. An iPad stuck on
iOS 12 (or older), or an Android 4.x tablet, gets *"This browser is no longer
supported"*. The companion app shows the same message because it uses the same
old web engine. These devices still have good screens, so this project gives
them a dashboard again.

**[See the demo](https://balexandre.github.io/ha-legacy-dashboard/)**: a
sample dashboard rendered by the app, with made-up data.

## What it does

**Legacy Dashboard** is a Home Assistant app (add-on). It reads a normal
dashboard that you build in Home Assistant, renders it **on the server** as
plain HTML, and serves it on its own port (`8124` by default).

- You design the dashboard in Home Assistant as usual, from any modern browser.
- The tablet only needs HTML forms, flexbox CSS and ES5 JavaScript.
- Buttons are ordinary `<form method="post">` submits, so they work everywhere,
  even with JavaScript off.
- A small ES5 script adds live updates. It listens on Server-Sent Events (with
  polling as a fallback) and swaps only the cards that changed.
- The page reloads itself when you edit the dashboard in Home Assistant.

It does **not** try to run the full Home Assistant frontend. There's no
more-info dialog and no editor, just the cards you put on the dashboard.
Graphs are drawn on the server as simple SVG.

```mermaid
flowchart LR
    HA["<b>Home Assistant</b><br/>dashboards and states"]
    App["<b>Legacy Dashboard app</b><br/>renders on the server"]
    Tablet["<b>Old tablet</b><br/>iPad on iOS 9-12<br/>Android 4.4+"]
    HA -- "websocket: config,<br/>states, changes" --> App
    App -- "plain HTML,<br/>live updates" --> Tablet
    Tablet -- "button tap<br/>(form POST)" --> App
    App -- "action" --> HA
```

## Target browsers

| Device | Browser | Status |
| --- | --- | --- |
| iPad on iOS 9-12 | Safari, home-screen web app | Target (first real device: iPad Air on iOS 12.5) |
| Android 4.4+ | Chrome / WebView / stock browser | Target (not yet tested on a real device) |
| Anything newer | Any | Works |

The constraints that drive the design are:

- **JavaScript:** ES5 only. No arrow functions, `let`/`const`, template strings,
  `Promise` or `fetch`; it uses `XMLHttpRequest` and `EventSource` instead.
- **CSS:** flexbox with `-webkit-` prefixes. No CSS grid, custom properties,
  flex `gap` or `clamp()`.
- **Dates:** all date maths happens on the server, because old engines parse
  ISO dates inconsistently.
- **TLS:** serve over plain HTTP on your LAN. Old devices often can't validate
  modern certificates.

## Installation

[![Open your Home Assistant instance and show the add repository dialog with this repository URL pre-filled.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fbalexandre%2Fha-legacy-dashboard)

1. Click the button above to add this repository to your Home Assistant. Or
   add it by hand: go to **Settings → Apps → App store**, open the **⋮** menu,
   choose **Repositories** and add
   `https://github.com/balexandre/ha-legacy-dashboard`.
2. Install **Legacy Dashboard**. Home Assistant builds it on your device, which
   takes a minute or two.
3. On the app's **Configuration** tab, list the dashboards it may show (their
   URL paths):

   ```yaml
   dashboards:
     - dashboard-kitchen
   language: en
   ```

4. Start the app, then open `http://<your-home-assistant>:8124/` on the tablet.
   Other dashboards from the list open with `/?d=<url_path>`, and views with
   `&v=<view path>`.

### Make a dashboard for the tablet

Create a new dashboard in **Settings → Dashboards** and build it with the
core cards listed below. Custom cards can't run on an old browser. They fall
back to a plain list of their entities, or a short note. See
[`examples/kitchen.yaml`](examples/kitchen.yaml) for a starting point.

### Tablet tips

**iPad:** open the page in Safari and choose **Share → Add to Home Screen**, so
it opens full screen. Set **Settings → Display & Brightness → Auto-Lock** to
**Never**, and use **Guided Access** (Settings → Accessibility) to lock the
iPad to the dashboard.

**Android:** use the built-in browser or a kiosk browser app. Add the page to
the home screen and keep the screen on while charging (Developer options →
*Stay awake*).

## Supported cards

| Card | Notes |
| --- | --- |
| `tile`, `button`, `entity`, `sensor` | Tapping toggles switches, fans and so on, or runs the card's `tap_action`. On light tiles the icon toggles and the rest opens a light panel (brightness, white temperature, colours). Tile `color` and `state_content` work. The sensor card draws its graph |
| Tile features | Toggle, light brightness/temperature, select options, numeric input, target temperature, climate/fan/humidifier/water heater modes, vacuum, lawn mower, alarm, cover, fan speed, lock, update, counter and media player controls, as buttons |
| `entities`, `glance` | Toggles, scene/script buttons, sections, dividers, weblinks, `secondary_info`, glance `columns` |
| `heading` | With entity badges |
| `markdown` | Templates are rendered live by Home Assistant |
| `clock` | Digital or analog, updated on the tablet every second |
| `weather-forecast` | Current conditions plus daily or hourly forecast |
| `todo-list`, `shopping-list` | Add items, tick them off, clear completed |
| `gauge` | Arc with `severity` or `segments` colours and `needle` |
| `history-graph`, `statistics-graph`, `statistic` | Drawn on the server as SVG lines, bars and timelines |
| `calendar`, `logbook` | Upcoming events (14 days) and recent entries as lists |
| `light`, `thermostat`, `alarm-panel`, `media-control` | Simple versions; media control shows the artwork and previous/play/next |
| `picture`, `picture-entity`, `picture-glance` | Images go through the app; camera snapshots refresh every 10 seconds |
| `picture-elements` | Icons, state icons, labels, badges and action buttons placed on the image, plus conditional elements |
| `iframe` | The page in a frame (the old browser has to be able to show it) |
| `map` | A list of the entities and where they are (no map tiles) |
| `horizontal-stack`, `vertical-stack`, `grid`, `conditional`, `entity-filter`, `area` | |


Views of type `sections`, `masonry` and `panel` are supported, including view
badges, tabs and subviews. Masonry views place cards in columns like Home
Assistant. Card and section `visibility` conditions based on states and screen
size work; user conditions are treated as visible. Entity states
are translated with Home Assistant's own translations, and icons come from
Material Design Icons (bundled).

`tap_action` supports `toggle`, `perform-action` (`call-service`), `navigate`
(within the allowed dashboards) and `url`. `more-info` opens the light panel for
lights and falls back to toggle for other entities that can be toggled. The
light panel offers the light's favourite colours when it has some (set them in
Home Assistant's light dialog), otherwise a fixed palette.

In `markdown` cards, `<ha-alert alert-type="info|warning|error|success">` boxes
are styled too.

### Colour by state

Core tiles have a fixed `color`. To colour by state, add one tile per state
with a `visibility` condition. Both Home Assistant and the tablet show only the
matching one:

```yaml
- type: tile
  entity: sensor.electricity_price
  color: red
  visibility:
    - condition: state
      entity: sensor.electricity_price_level
      state: red
```

In `markdown` cards, `<font color="#e53935">text</font>` works in Home
Assistant and on the tablet.

## Security

The page has **no login**. Anyone who can reach port 8124 can see the listed
dashboards and press their buttons. The app only runs actions that appear on
those dashboards: every button posts an id that the server looks up from what
it rendered, so a client can't call arbitrary services. Keep the port on your
LAN or VPN; don't forward it to the internet.

## Development

The app is plain Python (aiohttp) with no build step:

- `legacy_dashboard/app/server.py`: websocket client, caches, HTTP endpoints
- `legacy_dashboard/app/render.py`: Lovelace config to HTML
- `legacy_dashboard/app/charts.py`: graphs and gauges as SVG
- `legacy_dashboard/app/static/`: ES5 script and CSS
- `tools/build_icons.py`: regenerates the bundled icon map from `@mdi/js`
- `tools/demo/`: the demo site. `build_demo.py` renders the sample dashboard in
  `demo_data.py` to static pages; a GitHub Action publishes it on every push

To run it against a Home Assistant instance from your computer, use a
long-lived access token:

```bash
docker build -t legacy-dashboard --build-arg BUILD_FROM=alpine:3.22 legacy_dashboard
```

```bash
docker run --rm -p 8124:8124 \
  -e HA_TOKEN=<long-lived token> \
  -e CORE_WS=ws://homeassistant.local:8123/api/websocket \
  -e CORE_HTTP=http://homeassistant.local:8123 \
  -e DASHBOARDS=dashboard-kitchen \
  -e TZ=Europe/Copenhagen \
  -v "$PWD/legacy_dashboard/app:/app" legacy-dashboard
```

The page and script are reloaded on every request, so edits to `static/` show
up right away. Restart the container after changing Python files.

## License

[MIT](LICENSE). Bundled icons are from
[Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache 2.0).
