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
