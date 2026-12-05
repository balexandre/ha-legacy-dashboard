# Changelog

## 0.1.0

- First version: renders Lovelace dashboards (sections, masonry and panel
  views) as plain HTML for old browsers, with live refresh over
  Server-Sent Events and polling as a fallback.

## 0.1.1

- Read the Supervisor token from s6-overlay's container environment, so the
  app can log in to Home Assistant.
- Use Home Assistant's own time zone.

## 0.1.2

- Tile `color` (HA colour names, hex or rgb): tints the icon, border and
  background while the entity is active, like HA does for the icon.

## 0.1.3

- Light tiles work like in HA: the icon toggles, the rest opens a light panel
  with power, brightness steps, white temperature presets and colour swatches
  (the light's favourite colours when it has them).
- Buttons wrap a styled span, because old WebKit can't lay out a `<button>` as
  a flex box; long states no longer overflow tiles.
- `<ha-alert>` in markdown cards is styled.

## 0.1.4

- Tile features `media-player-playback` (previous, play/pause, next) and
  `media-player-volume-buttons` / `media-player-volume-slider` (− and + with
  the volume in between; quick repeated taps add up).
- Media players show the current title and artist while playing.

## 0.1.5

- Links (light panel, tabs, navigation) open in the same page. In an iOS
  home-screen web app they used to open in Safari.

## 0.1.6

- App icon: home-screen icons for iPad/iPhone and Android, a favicon, and an
  icon for the app store in Home Assistant.

## 0.2.0

- `picture-elements` cards: the image with icons, state labels, badges and
  action buttons placed on it, and conditional elements.
- Sections views size their columns by the sections' total `column_span`,
  like Home Assistant.
- Icons: real MDI names win over aliases (`mdi:power` was showing the
  exponent icon, `mdi:stop` an octagon).

## 0.2.1

- New cards, drawn on the server as SVG: `history-graph` (lines per unit and
  a timeline for on/off states), `statistics-graph`, `statistic`, plus the
  sensor card's graph. Also `calendar` (next 14 days), `logbook` and
  `iframe`.
- `gauge`: a real arc, with `severity` or `segments` colours and `needle`.
- `clock`: analog clocks and `time_format`/seconds options.
- Tile features: toggle, light brightness and temperature, select options,
  numeric input, target temperature, climate/fan/humidifier/water heater
  modes, vacuum, lawn mower, alarm, cover, fan speed, lock, update and
  counter controls. Tile `state_content` too.
- `media-control` shows the artwork with previous/play/next buttons.
- `glance` honours `columns`; masonry views place cards in columns like HA
  (shortest column first); screen `visibility` conditions work; subviews
  show a Back button.
- Camera images refresh every 10 seconds; battery sensors get a level icon;
  `picture-glance` shows states with `show_state`.
- Image, button and event states show as relative times, like HA.

## 0.2.2

- Images from Home Assistant's `www` folder (`/local/...`) load again when
  the app runs on Home Assistant. The Supervisor proxy only forwards `/api/`
  paths, so these now come straight from Core.

## 0.2.3

- Tile feature buttons (brightness steps, colours, on/off) centre their
  text on old WebKit, which couldn't resolve their percentage height.

## 0.2.4

- Demo site: a sample dashboard rendered by the app on GitHub Pages, rebuilt
  on every push. `app.js` has a demo mode (no live updates; buttons explain
  that it's a demo).
