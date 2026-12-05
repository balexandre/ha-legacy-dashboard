# Legacy Dashboard

Shows Home Assistant dashboards on tablets whose browsers are too old for the
normal frontend (for example an iPad on iOS 9 to 12, or Android 4.4).

Build the dashboard in Home Assistant as usual, then open
`http://<home-assistant>:8124/` on the tablet. The app renders the dashboard on
the server as plain HTML. Buttons are ordinary forms, and a small ES5 script
refreshes the cards when states change.

## Options

- `dashboards`: the dashboard URL paths this app may show (for example
  `dashboard-kitchen`). The first one is the default; others open with
  `/?d=<url_path>`. Only these dashboards are served.
- `language`: language for state names (`en`, `da`, ...).

## Supported cards

tile, button, entities, glance, sensor, entity, heading, markdown (templates
work), clock, weather-forecast, light, thermostat, gauge, alarm-panel,
todo-list, shopping-list, media-control, picture, picture-entity,
picture-glance, horizontal-stack, vertical-stack, grid, conditional,
entity-filter and area. Card `visibility` conditions on states work; screen
and user conditions are treated as visible.

Custom cards fall back to a list of their `entity`/`entities`, or a short note.
Graphs are not drawn.

## Security

There's no login: anyone who can reach port 8124 can see the listed dashboards
and press their buttons (only actions that are on those dashboards). Keep the
port on your LAN.
