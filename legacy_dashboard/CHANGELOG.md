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
