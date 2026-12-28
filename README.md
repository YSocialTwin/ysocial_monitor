# ysocial_monitor

<p align="center">
  <img src="docs/banner.png" alt="ysocial_monitor: terminal dashboard for your simulations, a companion tool for YSocial">
</p>

> Follow your YSocial simulations from a terminal and, with the [Android app](https://github.com/YSocialTwin/ysocial_monitor_app), from your phone.

<p align="center">
  <a href="https://github.com/YSocialTwin/YSocial"><b>YSocial</b></a> &nbsp;·&nbsp;
  <a href="https://github.com/YSocialTwin/ysocial_monitor_app">Android app</a> &nbsp;·&nbsp;
  <a href="ops/README.md">Operations</a> &nbsp;·&nbsp;
  <a href="https://ysocialtwin.github.io/ysocial_monitor/"><b>Documentation</b></a> &nbsp;·&nbsp;
  <a href="https://y-not.social/">Website</a>
</p>

<p align="center">
  <a href="https://www.gnu.org/licenses/gpl-3.0"><img src="https://img.shields.io/badge/License-GPL%20v3-blue.svg" alt="License: GPL v3"></a>
</p>

**Contents:** [Overview](#overview) · [Features](#features) · [Requirements](#requirements) · [Installation](#installation) · [Usage](#usage) · [Android app](#android-app) · [Configuration](#configuration) · [Documentation](#documentation) · [Testing](#testing) · [Contributing](#contributing) · [Citation](#citation) · [License](#license)

## Overview

YSocial is a digital twin of an online social media platform whose agents are driven by Large Language Models. This repository is a **companion tool** for people running [YSocial](https://github.com/YSocialTwin/YSocial) simulations: a terminal dashboard that shows which experiments are advancing and how the scheduler is doing, also over SSH.

It runs outside the YSocial checkout, opens the dashboard database read-only and stores its own observations separately. It is not a plugin: you install it on its own, not from the *Plugins* page of the admin panel.

<p align="center">
  <img src="docs/assets/images/screens/term-overview.webp" width="760" alt="Terminal dashboard: experiments grouped by state, with progress and estimated end (invented data)">
</p>

Step-by-step guides, in English and Italian, with screenshots and a command builder, are on the [documentation site](https://ysocialtwin.github.io/ysocial_monitor/).

The repository also ships [operations commands](ops/README.md) for Linux and macOS (start, stop, restart, archive), installed together with the monitor. Unlike the monitor, **they can stop jobs and move or delete data**.

## Features

- Experiments grouped by state (running, scheduled, completed, stopped, failed), with progress, throughput and estimated completion
- Scheduler view with active capacity and queue projections
- Alerts for stalled, slow, failed or inconsistent runs and for low disk space
- Machine resources, with optional GPU, Ray, process and Ollama probes
- Text, JSON and CSV snapshots for scripts; JSON and CSV leave out names, paths, models, PIDs and logs
- Named profiles, one per database
- Statistics of each experiment (overview, population, network, visibility) through the SimulationShelf plugin: [`ysocial-stats`](#statistics)
- English (default) or Italian interface
- No listening socket unless you start the optional read-only [remote API](docs/api.md), used by the [Android app](https://github.com/YSocialTwin/ysocial_monitor_app)
- Operations commands for a dedicated YSocial checkout: start, status, stop, restart, and a verified experiment archive

## Requirements

- Linux, macOS or Linux under WSL (Linux has the most complete monitor probes)
- Python 3.11 or newer; [psutil](https://pypi.org/project/psutil/) and [Textual](https://textual.textualize.io/) are installed as dependencies
- Read access to a YSocial **SQLite** dashboard database (PostgreSQL and native Windows are not supported)
- For the operations commands: GNU Screen and `lsof` (both included in macOS; `apt install screen lsof` on Ubuntu)
- A UTF-8 terminal, preferably 120 columns by 32 rows or larger

## Installation

```bash
git clone https://github.com/YSocialTwin/ysocial_monitor.git
cd ysocial_monitor
bash install.sh
```

Open a new terminal afterwards. The installer works on Linux and macOS, without administrator rights:

- `ysocial-monitor` and `ysocial-stats`, in their own environment under `~/.local/share/ysocial-monitor`
- the 14 [operations commands](#operations-commands) (`ysocial-start`, `ysocial-stop`, `ysocial-archive`, …) in `~/.local/bin`
- `PATH` and aliases, added once to `~/.zshrc` (zsh) or `~/.bashrc` (bash; on macOS also `~/.bash_profile`)

This is the complete suite: nothing else needs to be installed for the commands. Options: `--monitor-only` (skip the operations commands), `--no-shell` (leave shell files alone), `--side-by-side` (keep older launchers). `YSOCIAL_PYTHON` selects the interpreter. Installing does not start, schedule or archive anything; review the [operations profile](ops/README.md) before using the commands.

`pipx install .`, `uv pip install .` and `python -m pip install .` install **only** `ysocial-monitor`, without the operations commands.

### Updating

```bash
ysocial-update            # pull the checkout and reinstall monitor, commands and aliases
ysocial-update --check    # only list the new commits
ysocial-update --no-pull  # reinstall from the checkout as it is
```

The installer writes `ysocial-update`: it remembers where the checkout is and the options you used, so keep the checkout. It only fast-forwards, and stops if your branch has diverged. If `~/.local/bin` already holds `ysocial-*` commands of your own, the installer lists them and stops before changing anything. Profiles, history and backups are preserved. Restart a running dashboard or collector to load the new code; update the operations commands when no jobs are running. Installations made before this command existed need one `git pull && bash install.sh`.

## Usage

### Monitor

```bash
ysocial-monitor init --database /absolute/path/to/YSocial/y_web/db/dashboard.db
ysocial-monitor check
ysocial-monitor
```

| Command | Behavior |
| --- | --- |
| `run` (default) | Start the interactive dashboard and sample until exit, or follow the running collector |
| `collect` | Keep sampling in the foreground without a UI |
| `attach` | Read the collector cache without starting a collector |
| `sample` | Write one sample to the local history when no collector owns the lock |
| `snapshot` or `--once` | Print a sample, using the existing collector if running |
| `snapshot --cached` | Print only a previously saved sample |
| `snapshot --format json` / `csv` | Export selected fields |
| `check` | Validate the source query and the optional archive mount |
| `profiles` | List the profiles |
| `token add` / `list` / `revoke` | Manage the tokens of the [remote API](docs/api.md) |
| `cert` | Create a self-signed certificate for the [remote API](docs/api.md) |
| `serve` | Publish the saved sample on the [remote API](docs/api.md), read-only |

In the dashboard, keys **1–8** switch views, **Enter** opens details, **/** searches, **?** shows help and **q** quits. See the [dashboard reference](docs/dashboard.md) for all keys, export fields and how progress and ETA are estimated.

For a remote machine, install and run the tool on the host that holds the database, using your own SSH alias:

```bash
ssh -t research-host 'ysocial-monitor --profile study attach'
```

### Statistics

With the [SimulationShelf](https://github.com/YSocialTwin/SimulationShelf) plugin installed in YSocial (optional: without it the monitor works as before and the app hides statistics):

```bash
ysocial-stats --profile study check        # plugin and Python in use
ysocial-stats --profile study show 7       # what has been computed for experiment 7
ysocial-stats --profile study compute 7    # compute what is missing or outdated
ysocial-stats --profile study copies       # which experiments are copies of one configuration
ysocial-stats --profile study compute 7 --all   # compute every copy of experiment 7
ysocial-stats --profile study show 7 --all      # median and spread over the copies
ysocial-stats --profile study export 7 --all    # CSV of every chart, full resolution, in statistics_7.zip
```

`show` accepts `--lang en|it` and `--json`; `compute` accepts `--force` and `--null-model` (the slow test against chance). Results go to the plugin's own store, so YSocial shows them too. The [remote API](docs/api.md#statistics) publishes them to the Android app.

### Operations commands

Installed by `bash install.sh`. They manage a local YSocial source checkout through `~/.config/ysocial-ops/control.toml`: set it up first with the [operations guide](ops/README.md). **Some of them stop jobs and move or delete data**; read [SECURITY.md](SECURITY.md).

To upgrade them, together with the monitor, use [`ysocial-update`](#updating).

**Platform**

| Command | What it does |
| --- | --- |
| `ysocial`, `ysocial-start` | Start YSocial in a detached GNU Screen session (`--check` only verifies the runtime) |
| `ysocial-status` | Show scheduler, jobs, listening port and Ray processes; changes nothing |
| `ysocial-stop` | Back up the dashboard database, then stop the scheduled group (after you type `STOP`), the application and its Ray processes |
| `ysocial-restart` | Stop, then start again only if the stop succeeded |

**Archive** (optional, needs a separate archive volume)

| Command | What it does |
| --- | --- |
| `ysocial-storage`, `ysocial-preview`, `ysocial-archive-preview` | Three names for the same read-only preview of what can be archived |
| `ysocial-archive [ID] --apply` | Move completed experiments to the archive, leaving a link; the local original is retained |
| `ysocial-verify [ID]` | Run a SQLite integrity check on an archived experiment |
| `ysocial-cleanup [ID] --apply` | **Delete** retained originals after the grace period and a new check |
| `ysocial-restore ID --apply` | Bring an experiment back to local storage (run cleanup first) |
| `ysocial-online` | Entry point for the actions above; `cycle --apply` archives and cleans up, as the optional timer does |
| `ysocial-archive-log` | Show the last 50 lines of the timer log |

Without `--apply`, archive, cleanup and restore move and delete nothing. Without an ID, archive and cleanup act on every eligible experiment.

## When the web interface stops answering

YSocial on Linux serves one request at a time unless it is started with `YSOCIAL_THREADED=1`: a single connection left half way, for instance by a VPN that drops, stops the whole interface. With `web_url` and `web_restart = true` in the profile, an administrator can act from the app:

1. **Close the connections**: the established connections of the web port are closed with `ss -K`; the process is not touched.
2. **Restart**: the web process alone is killed (never stopped the normal way, which would stop every experiment too) and started again with the same command, folder, environment and Screen session name.

Closing connections needs root, so a systemd unit does that and only that: its command is the system's `ss` with a fixed port. The restart runs as your user. Write the units and install them once:

    ysocial-monitor --profile lab web-restart --units ~/ysocial-web-units
    # read them, then run the two sudo lines the command prints

After the units are installed, restart the API service. From the server, `ysocial-monitor --profile lab web-restart` does the restart by hand.

Limits:

- `web_url` must point to the web process itself, not to a reverse proxy.
- Linux with systemd. On macOS only the command works.
- The simulations go on, but the restarted web interface may not watch over the processes started by the previous one (its watchdog keeps them in memory).
- To restart a web interface that is no longer there at all, the monitor keeps how it was started, environment included, in a private file (`web-launch.json`, mode 0600) of the profile state.

## Android app

The [app](https://github.com/YSocialTwin/ysocial_monitor_app) shows experiments, resources, alerts, statistics and settings of one or more servers, with notifications and home screen widgets. On the server:

```bash
ysocial-monitor --profile study cert                      # once; prints two settings for the profile
# add them to the profile, with api_login = true
ysocial-monitor --profile study serve --host VPN_ADDRESS  # with the collector running
```

Then **Add server** in the app and compare the certificate fingerprint with the one printed by `serve`. Token sign-in, the permanent service and the firewall are covered in [Connect the phone](https://ysocialtwin.github.io/ysocial_monitor/connect/).

## Configuration

`init` writes a profile and refuses to overwrite one. Without `--database` it looks in `$YSOCIAL_HOME` if set, otherwise in the working directory and `~/YSocial`, for `y_web/db/dashboard.db`, `db/dashboard.db` or `dashboard.db`.

```bash
ysocial-monitor --profile study init --database /absolute/path/to/dashboard.db
ysocial-monitor --profile study run
```

| Item | Default location |
| --- | --- |
| Profile | `~/.config/ysocial-monitor/<profile>.toml` |
| Metrics, lock and view state | `~/.local/state/ysocial-monitor/<profile>/` |
| Experiments | next to the database's `db` directory |

Absolute `XDG_CONFIG_HOME` and `XDG_STATE_HOME` are honored. All options, with their defaults, are in [examples/profile.example.toml](examples/profile.example.toml); the main ones are:

| Option | Meaning |
| --- | --- |
| `language` | `"en"` or `"it"` |
| `interval`, `retention_days` | Sampling period (10–300 s) and metric history |
| `stall_minutes`, `slow_fraction` | Thresholds for stalled and slow runs |
| `disk_warning_gib` | Low disk space alert |
| `storage_minutes` | How often experiment sizes are measured, on a separate thread |
| `restart_alert` | Alert after this many restarts of one run within an hour |
| `stats_plugin`, `stats_python`, `stats_compute` | [Statistics](docs/api.md#statistics): where the plugin and its Python are, and whether the app may ask for computation |
| `log_errors` | [Errors from the logs](docs/api.md#errors-from-the-logs) in the app, filtered; off by default |
| `show_config` | Parameters and configuration files of an experiment in the app, filtered; off by default |
| `frontend_control` | Load and unload the web interface of experiments from the app (administrators, and researchers on their own); writes the experiment status in the dashboard database; off by default |
| `web_restart` | Let an administrator close the stuck connections of the web interface, or restart it, from the app; needs `web_url` and the units of `web-restart --units`; off by default |
| `web_url`, `web_timeout` | Optional check that a YSocial page answers, e.g. `"http://127.0.0.1:8080/"`; off by default |
| `api_host`, `api_port`, `api_tls_cert`, `api_tls_key` | Address and optional TLS of the [remote API](docs/api.md) |
| `api_login`, `api_token_days` | [Sign-in with YSocial accounts](docs/api.md#password-login), HTTPS only; off by default |
| `gpu`, `ray`, `processes`, `scheduler_logs`, `ollama_url` | Optional probes |
| `archive_root`, `archive_mount`, `archive_uuid`, `retired_root` | Optional, read-only archive monitoring |

Paths must be absolute or start with `~/`. Restart the collector and the UI after editing a profile. Use one profile per database, and a new profile if you replace a database. Profiles never need credentials.

## Project structure

```
src/ysocial_monitor/   the dashboard package
ops/                   operations commands (Linux, macOS) and their tests
examples/              profile and systemd service templates
tests/                 smoke test on a synthetic database
scripts/               banner generator
install.sh             installs monitor, commands and aliases
docs/                  documentation site, dashboard and API references, banner
```

## Documentation

- [Documentation site](https://ysocialtwin.github.io/ysocial_monitor/) (source in `docs/`; published by `.github/workflows/pages.yml`)
- [Dashboard reference](docs/dashboard.md): keys, exports, interpretation, background service
- [Remote API](docs/api.md): setup, HTTPS and endpoints
- [Operations](ops/README.md): installation, configuration and command reference
- [Security and privacy](SECURITY.md): read it before sharing logs, screenshots or exports
- [Changelog](CHANGELOG.md)
- [YSocial documentation](https://ysocialtwin.github.io/)

## Testing

```bash
python -m pip install -e .
python tests/smoke.py        # add --ui to drive the Textual interface
python tests/stats_smoke.py  # statistics, against a stand-in for the plugin
```

The operations scripts have their own tests; run them as an unprivileged user (`screen` and `lsof` installed, `psutil` too on macOS):

```bash
python ops/test_control.py
python ops/test_runtime.py
python ops/test_online.py
```

These tests use temporary synthetic data. `ops/test_online.py` needs a second filesystem (`/dev/shm` on Linux; set `YSOCIAL_TEST_VOLUME` on macOS). `ops/test_e2e.py` installs into the real `HOME` and is meant for throwaway CI accounts only. GitHub Actions runs everything on Linux and macOS.

## Contributing

Contributions are welcome. Fork the repository, create a branch for your change and open a pull request describing it. Run the tests before opening a pull request.

## Citation

If you use YSocial in your research, please cite:

```bibtex
@article{rossetti2026ysocial,
  title={YSocial: An artificial intelligence powered social media virtual twin},
  author={Rossetti, Giulio and Stella, Massimo and Cazabet, R{\'e}my and Abramski, Katherine and Citraro, Salvatore and Cau, Erica and Failla, Andrea and Morini, Virginia and Pansanella, Valentina},
  journal={Big Data \& Society},
  volume={13},
  number={3},
  pages={20539517261431576},
  year={2026},
  publisher={SAGE Publications Sage UK: London, England}
}
```

## License

Released under the GNU General Public License v3.0. See [LICENSE](LICENSE) for details.
