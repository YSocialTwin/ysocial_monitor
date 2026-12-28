# Remote API

`ysocial-monitor serve` publishes the last saved sample as JSON, for the [Android app](https://github.com/YSocialTwin/ysocial_monitor_app). It is off unless you start it. It writes nothing to YSocial and has no commands, except the optional [computation of statistics](#statistics). With server-made tokens it reads `metrics.db` only; [password login](#password-login) also reads accounts and sharing from the dashboard database.

The collector must be running, as the same account and profile (`run`, `collect` or the systemd service).

## Setup

```bash
ysocial-monitor --profile study token add phone     # prints the token once
ysocial-monitor --profile study serve --host 10.0.0.1
```

`--host` is one IP address of the machine, normally its VPN address; listening on all interfaces is refused. Set `api_host` and `api_port` (default 8765) in the profile to omit the options. `token list` and `token revoke NAME` manage tokens; use one per device. Revocation takes effect immediately.

To keep it running, see [`examples/ysocial-monitor-api@.service`](../examples/ysocial-monitor-api@.service).

## Password login

Users can sign in from the app with their YSocial e-mail and password. It needs HTTPS:

```bash
ysocial-monitor --profile study cert      # creates the certificate and prints the two settings
```

```toml
api_login = true
api_token_days = 90
```

The password is checked against the YSocial hash and never stored: the app receives a token. Each account sees what it sees in YSocial:

| Role | Experiments |
| --- | --- |
| `admin` | All |
| `researcher` | Own, shared with them, and the groups of those shared with them |
| Others | Login refused |

Queue estimates (computed over everyone's experiments) and loaded Ollama models are shown to administrators only. Machine resources and system alerts are visible to all accounts.

A token stops working after `api_token_days`, when the password changes, or when the account is removed or loses its role. Ten failed attempts block an address for a minute and an e-mail for a quarter of an hour. On plain HTTP login stays off (loopback excepted).

To limit a token to an account without a password: `token add NAME --user EMAIL`. A token without `--user` sees everything.

## HTTPS

Plain HTTP relies entirely on the network for confidentiality: use it only inside a VPN you trust. `ysocial-monitor cert` creates a self-signed certificate (with `openssl`), or make one yourself:

```bash
openssl req -x509 -newkey rsa:2048 -nodes -days 825 -subj /CN=ysocial-monitor \
  -keyout ~/.config/ysocial-monitor/api.key -out ~/.config/ysocial-monitor/api.pem
chmod 600 ~/.config/ysocial-monitor/api.key
```

```toml
api_tls_cert = "~/.config/ysocial-monitor/api.pem"
api_tls_key = "~/.config/ysocial-monitor/api.key"
```

`serve` prints the certificate SHA-256 fingerprint at start. In the app, **Read certificate** shows the fingerprint it receives: compare the two and confirm; the app then accepts that certificate only.

## Endpoints

All require `Authorization: Bearer <token>`, except login.

| Path | Content |
| --- | --- |
| `POST /api/v1/login` | `{"email", "password", "device"}` → `{"token", "expires", "user"}` |
| `POST /api/v1/logout` | Revokes the login token used |
| `/api/v1/status` | Sample time and age, counts, scheduler, machine resources with one hour of history, alerts, experiment summaries (with `platform_type` and `simulator_type`), and the configured `web_url` |
| `/api/v1/access` | The experiments whose web interface is loaded: `id`, `name`, `platform_type`, `path` to open it and, when self-registration offers it, `signup_path`. Paths are relative to `web_url`. Read from the YSocial database, so it answers also without the collector |
| `/api/v1/experiments/<id>` | One experiment, with statistics, trend and clients |
| `GET /api/v1/experiments/<id>/stats?lang=en\|it` | [Statistics](#statistics) as sections, groups and blocks |
| `GET /api/v1/stats/experiments` | Per visible experiment: `stats` (`ready`, `partial`, `stale`, `none`) and, for copies, `group` and `group_name` |
| `POST /api/v1/experiments/<id>/stats` | `{"force": false, "null_model": false}` → asks for their computation (202) |

Errors are `{"error": "..."}` with status 400, 401 (token or password), 403 (login or computation off), 404, 429 (ten failed attempts in a minute from one address, or too many statistics requests) or 503 (no sample yet).

Responses include experiment, group, client and model names. They leave out paths, database references, process IDs, process lists and logs. New fields may be added within `v1`; removing or changing one requires `v2`.

## Statistics

### Copies of a configuration

Experiments with the same configuration (server, clients, population, prompts; seed, name, port and duration do not count) are copies, as in SimulationShelf. `scope=group` on the statistics of one of them (`?lang=it&scope=group`, or `"scope": "group"` in the body of the `POST`) reads or computes all of them: values are medians with the first and third quartile (minimum and maximum below 4 copies), put together by the plugin's own functions. A figure then has a `range` and a chart series `lo` and `hi`. Only the copies the caller may see are counted.

## Export

`GET /api/v1/experiments/<id>/export?lang=en|it` (with `&scope=group` for the copies) returns the data behind the charts at full resolution: `files`, one per chart or table, each with `name` (a path), `section`, `group`, `title` and `text` (CSV; column names are `series`, the axes, and `low`, `high` for copies). Points are neither thinned nor rounded. The same visibility rules as for the statistics apply; `available: false` with a `reason` when they cannot be read.

The plugin is optional. Without it the status says `"stats": false`, the app shows no statistics, computation is refused and everything else works as before.

With the [SimulationShelf](https://github.com/YSocialTwin/SimulationShelf) plugin installed in YSocial, the API also serves the statistics of each experiment: the same measures, from the same store, as the plugin's pages. `ysocial-monitor` does not compute anything of its own, and the plugin is not changed.

```bash
ysocial-stats --profile study check          # which plugin and which Python are used
ysocial-stats --profile study compute 7      # compute what is missing or outdated for experiment 7
ysocial-stats --profile study show 7 --lang it
ysocial-stats --profile study compute 7 --null-model   # also the test against chance (slow, needs NumPy)
```

Run these as the account that runs YSocial and the API, so that all of them see the same store. The plugin is looked for in `external/SimulationShelf` of the YSocial folder, and run with the Python of the running YSocial (it needs the plugin's libraries, which `ysocial-monitor` does not). Set `stats_plugin` and `stats_python` in the profile when they are elsewhere.

Computing on request from the app is off by default:

```toml
stats_compute = true
```

With it, any account or token that can see an experiment can ask for its statistics; with [password login](#password-login) those are administrators and researchers. One computation runs at a time, at low priority, with at most five waiting. Pending requests are forgotten when the API restarts; what was computed is kept.

The answer of `GET` has `available` (with `reason`: `no_plugin`, `no_python`, `no_experiment`, `no_folder`, `timeout` or `plugin_error` when false), `status` (`computed`, `stale`, `missing`), `job` (`state`, `progress`), `can_compute` and `sections`. Sections hold groups, groups hold blocks of type `heading`, `figures`, `chart`, `bars`, `matrix`, `note` or `compute` (something that can be computed on request, named by `subject`), with their texts already in the requested language. A client leaves out the types it does not know.

The sections follow SimulationShelf's pages for one simulation: overview, population, network and visibility. Not reproduced: comparisons between simulations, the choice of an earlier day for the degree distributions, hourly networks, and the configuration and files of the experiment.

## Queue of computations

`&at=<day>` on the statistics gives the degree distributions of that day (the last by default). `"hourly": true` in the body of the `POST` computes the network hour by hour, which is slow and never done unasked.

`GET /api/v1/stats/sensitivity?ids=1,2g,3&lang=en|it` compares two to four configurations, the first being the reference; a `g` after an id takes all its copies. The answer has `blocks` like the statistics: the settings that differ (only with `show_config`) and the differences in visibility.

`GET /api/v1/experiments/<id>/config` (profile option `show_config`, off by default) gives the parameters as tables and the list of files; `GET .../config/file?path=<path>` the text of one configuration file, at most 200,000 characters. Secrets are masked, and addresses, paths and e-mails removed. The filter recognises what usually identifies them, not every private detail a prompt may contain. Databases, populations and logs are listed but never sent.

`GET /api/v1/jobs` lists what waits, runs or ended lately (also from before a restart of the service), limited to the experiments the caller may see: `experiment`, `copies`, `null_model`, `state` (`queued`, `running`, `done`, `failed`, `cancelled`), `progress` and, while waiting, `position`. One computation runs at a time.

`POST /api/v1/experiments/<id>/stats/cancel` (with `{"scope": "group"}` for the job over the copies) drops a waiting job or stops the running one. It needs `stats_compute`, like asking. Results already stored stay.

## Errors from the logs

Off by default: add `log_errors = true` to the profile and restart the service. `GET /api/v1/experiments/<id>/errors` then returns up to 20 recent error lines from the `.log` files of the experiment's folder (`file`, `time`, `level`, `text`, `count`). Absolute paths are cut to the file name; addresses, e-mail addresses, keys, tokens and the host name are replaced. The filter cannot recognise everything: an error message may quote text a simulation handled, so enable it only if the people who can sign in may read that.

## Acting on the web interface

`POST /api/v1/experiments/<id>/frontend` with `{"active": true|false}` loads or unloads the web interface of an experiment (profile option `frontend_control`, off by default). Administrators and tokens made on the server may switch any experiment, researchers those they see. `GET /api/v1/access` says with `control` whether the caller can.

With `web_restart = true`, the status of an administrator (or of a token made on the server) has `web_control`:

    {"unstick": {"ready": true, "state": "idle", "asked": null, "finished": null, "connections": null},
     "restart": {"ready": true, "state": "idle", "asked": null, "finished": null, "code": null, "connections": null}}

`ready` says that the systemd unit is watching. States of `unstick`: `idle`, `running`, `done` (the web answers), `still_stuck`, `not_picked_up`. States of `restart`: `idle`, `asked`, `running`, `done`, `failed` (`code`: `stuck`, `unknown`, `port_taken`, `no_answer`, `busy`, `error`), `not_picked_up`. `connections` counts those of the web port before acting: `established`, `close_wait`, `waiting`.

- `POST /api/v1/web/unstick` and `POST /api/v1/web/restart`, no body: 202 with `web_control`; 403 if disabled or not an administrator; 409 if already going on or just done.

`GET /api/v1/experiments/<id>/config` also returns `highlights` (label, value) and `components` (server and each
client), each with `subjects` holding `groups` of `entries`. The `kind` of an entry says how to show it: `value`,
`text`, `flag` (`on`), `chips` (`items`), `shares` (`items` with `value` from 0 to 1, `unused`), `profile` (24
`values`), `hours` (`rows`), `matrix` (`names`, `rows`), `ranges` (`items` with `from` and `to`). Logs and backups
are left out of `files`.
