---
title: "Install on the server"
subtitle: "The monitor goes on the machine that runs YSocial."
permalink: /install-server/
tabs: false
goal: "A collector that records your simulations."
needs: "A shell on the YSocial machine."
time: "10 minutes"
---

## Requirements

| | |
|---|---|
| System | Linux, macOS or WSL |
| Python | 3.11 or newer |
| Data | read access to a YSocial **SQLite** dashboard database (no PostgreSQL) |
| Operations commands | GNU Screen and `lsof` |

## Install

Log in with the account that runs YSocial, without administrator rights:

```bash
git clone https://github.com/YSocialTwin/ysocial_monitor.git
cd ysocial_monitor
bash install.sh
```

Open a new terminal. You now have `ysocial-monitor`, `ysocial-stats`, `ysocial-update` and the <a href='{{ site.baseurl }}/operations/'>operations commands</a>. Use `bash install.sh --monitor-only` to leave the latter out.

## First run

```bash
ysocial-monitor --profile study init --database /absolute/path/to/YSocial/y_web/db/dashboard.db
ysocial-monitor --profile study check
ysocial-monitor --profile study
```

`init` writes `~/.config/ysocial-monitor/study.toml` and never overwrites an existing one. Press **q** to leave the dashboard.

## Keep collecting

The app shows what the collector saved, so keep it running. On Linux, as a user service:

```bash
mkdir -p ~/.config/systemd/user
cp examples/ysocial-monitor@.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ysocial-monitor@study.service
journalctl --user -u ysocial-monitor@study.service -n 40
sudo loginctl enable-linger "$USER"   # keep it running after logout
```

## Update

```bash
ysocial-update            # pull and reinstall everything
ysocial-update --check    # only list what is new
```

Then restart the collector and the API service, and check `ysocial-monitor --version`.

> A separate administrator login can get the same commands: see the <a href='{{ site.baseurl }}/operations/'>operations page</a>.
{: .ys-tip}
