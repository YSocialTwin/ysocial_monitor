---
title: "Configuration"
subtitle: "One profile per database; sensible defaults."
permalink: /configuration/
tabs: false
---

Each profile is a TOML file, `~/.config/ysocial-monitor/<name>.toml`, written by `init` with every option. **Change the existing line** (a repeated key makes the file invalid), use absolute paths or `~/…`, then restart collector, dashboard and API.

{% include lab.html name="options" %}

## Where things are

| | Location |
|---|---|
| Profile | `~/.config/ysocial-monitor/<profile>.toml` |
| History and state | `~/.local/state/ysocial-monitor/<profile>/` |

## Optional features of the app

All are off by default.

- **`show_config`**: parameters and files. Secrets, addresses and paths are filtered, but a filter cannot recognise every sensitive sentence in a prompt.
- **`log_errors`**: errors from the logs, which may quote text a simulation handled.
- **`stats_compute`**: computation of statistics on request, one at a time and at low priority.
- **`frontend_control`**: load and unload the web interface of experiments from the app. It writes the experiment status in the dashboard database.
- **`web_restart`**: see below.

## Unblocking the web interface

Unless started with `YSOCIAL_THREADED=1`, YSocial on Linux serves one request at a time: a connection left half open by a dropped VPN can stop the whole interface. With `web_url` and `web_restart = true`, an administrator can close the stuck connections or restart the web process from the app (Linux with systemd):

```bash
ysocial-monitor --profile study web-restart --units ~/ysocial-web-units
# read the files, then run the two sudo lines the command prints
```

Then restart the API service. Simulations keep running; `web_url` must point to the web process itself, not to a proxy.
