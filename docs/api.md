# Remote API

`ysocial-monitor serve` publishes the last saved sample as JSON, for the [Android app](https://github.com/YSocialTwin/ysocial_monitor_app). It is off unless you start it. It reads `metrics.db` only: it never opens the YSocial database, writes nothing and has no commands.

The collector must be running, as the same account and profile (`run`, `collect` or the systemd service).

## Setup

```bash
ysocial-monitor --profile study token add phone     # prints the token once
ysocial-monitor --profile study serve --host 10.0.0.1
```

`--host` is one IP address of the machine, normally its VPN address; listening on all interfaces is refused. Set `api_host` and `api_port` (default 8765) in the profile to omit the options. `token list` and `token revoke NAME` manage tokens; use one per device. Revocation takes effect immediately.

To keep it running, see [`examples/ysocial-monitor-api@.service`](../examples/ysocial-monitor-api@.service).

## HTTPS

Plain HTTP relies entirely on the network for confidentiality: use it only inside a VPN you trust. For TLS, create a certificate and set the two options:

```bash
openssl req -x509 -newkey rsa:2048 -nodes -days 825 -subj /CN=ysocial-monitor \
  -keyout ~/.config/ysocial-monitor/api.key -out ~/.config/ysocial-monitor/api.pem
chmod 600 ~/.config/ysocial-monitor/api.key
```

```toml
api_tls_cert = "~/.config/ysocial-monitor/api.pem"
api_tls_key = "~/.config/ysocial-monitor/api.key"
```

`serve` prints the certificate SHA-256 fingerprint at start. Enter it in the app profile: the app then accepts that certificate only.

## Endpoints

All require `Authorization: Bearer <token>` and accept `GET` only.

| Path | Content |
| --- | --- |
| `/api/v1/status` | Sample time and age, counts, scheduler, machine resources with one hour of history, alerts, experiment summaries |
| `/api/v1/experiments/<id>` | One experiment, with statistics, trend and clients |

Errors are `{"error": "..."}` with status 401 (token), 404, 429 (ten failed attempts in a minute from one address) or 503 (no sample yet).

Responses include experiment, group, client and model names. They leave out paths, database references, process IDs, process lists and logs. New fields may be added within `v1`; removing or changing one requires `v2`.
