# ysocial_monitor

<p align="center">
  <img src="docs/banner.png" alt="ysocial_monitor: terminal dashboard for your simulations, a companion tool for YSocial">
</p>

> Local terminal dashboard and metrics collector for YSocial.

<p align="center">
  <a href="https://github.com/YSocialTwin/YSocial"><b>YSocial</b></a> &nbsp;·&nbsp;
  <a href="ops/README.md">Linux operations</a> &nbsp;·&nbsp;
  <a href="#documentation">Documentation</a> &nbsp;·&nbsp;
  <a href="https://y-not.social/">Website</a>
</p>

<p align="center">
  <a href="https://www.gnu.org/licenses/gpl-3.0"><img src="https://img.shields.io/badge/License-GPL%20v3-blue.svg" alt="License: GPL v3"></a>
</p>

**Contents:** [Features](#features) · [Requirements](#requirements) · [Installation](#installation) · [Usage](#usage) · [Configuration](#configuration) · [Documentation](#documentation) · [Testing](#testing) · [Contributing](#contributing) · [Citation](#citation) · [License](#license)

## Overview

YSocial is a digital twin of an online social media platform whose agents are driven by Large Language Models. This repository is a **companion tool** for people running [YSocial](https://github.com/YSocialTwin/YSocial) simulations: a terminal dashboard that shows which experiments are advancing and how the scheduler is doing, also over SSH.

It runs outside the YSocial checkout, opens the dashboard database read-only and stores its own observations separately. It is not a plugin: you install it on its own, not from the *Plugins* page of the admin panel.

The repository also ships optional [Linux operations](ops/README.md) scripts (start, stop, restart, archive). Unlike the monitor, **they can stop jobs and move or delete data**, and are installed separately.

## Features

- Experiments grouped by state (running, scheduled, completed, stopped, failed), with progress, throughput and estimated completion
- Scheduler view with active capacity and queue projections
- Alerts for stalled, slow, failed or inconsistent runs and for low disk space
- Machine resources, with optional GPU, Ray, process and Ollama probes
- Text, JSON and CSV snapshots for scripts; JSON and CSV leave out names, paths, models, PIDs and logs
- Named profiles, one per database
- English (default) or Italian interface
- No server and no listening socket

## Requirements

- Linux, macOS or Linux under WSL (Linux has the most complete probes)
- Python 3.11 or newer; [psutil](https://pypi.org/project/psutil/) and [Textual](https://textual.textualize.io/) are installed as dependencies
- Read access to a YSocial **SQLite** dashboard database (PostgreSQL and native Windows are not supported)
- A UTF-8 terminal, preferably 120 columns by 32 rows or larger

## Installation

```bash
git clone https://github.com/YSocialTwin/ysocial_monitor.git
cd ysocial_monitor
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

The monitor's environment can differ from YSocial's. `pipx install .` works too, as do uv:

```bash
uv venv .venv
uv pip install --python .venv/bin/python .
```

and micromamba:

```bash
micromamba create -y -n ysocial-monitor -c conda-forge python=3.12 pip
micromamba run -n ysocial-monitor python -m pip install .
```

## Usage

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

In the dashboard, keys **1–8** switch views, **Enter** opens details, **/** searches, **?** shows help and **q** quits. See the [dashboard reference](docs/dashboard.md) for all keys, export fields and how progress and ETA are estimated.

For a remote machine, install and run the tool on the host that holds the database, using your own SSH alias:

```bash
ssh -t research-host 'ysocial-monitor --profile study attach'
```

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
| `gpu`, `ray`, `processes`, `scheduler_logs`, `ollama_url` | Optional probes |
| `archive_root`, `archive_mount`, `archive_uuid`, `retired_root` | Optional, read-only archive monitoring |

Paths must be absolute or start with `~/`. Restart the collector and the UI after editing a profile. Use one profile per database, and a new profile if you replace a database. Profiles never need credentials.

## Project structure

```
src/ysocial_monitor/   the dashboard package
ops/                   optional Linux operations scripts and their tests
examples/              profile and systemd service templates
tests/                 smoke test on a synthetic database
scripts/               banner generator
docs/                  dashboard reference and banner
```

## Documentation

- [Dashboard reference](docs/dashboard.md): keys, exports, interpretation, background service
- [Linux operations](ops/README.md): installation, configuration and command reference
- [Security and privacy](SECURITY.md): read it before sharing logs, screenshots or exports
- [Changelog](CHANGELOG.md)
- [YSocial documentation](https://ysocialtwin.github.io/)

## Testing

```bash
python -m pip install -e .
python tests/smoke.py        # add --ui to drive the Textual interface
```

On Linux, the operations scripts have their own tests; run them as an unprivileged user (`screen` and `lsof` installed):

```bash
python ops/test_control.py
python ops/test_runtime.py
python ops/test_online.py
```

All tests use temporary synthetic data and never touch a real installation. GitHub Actions runs them on each push.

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
