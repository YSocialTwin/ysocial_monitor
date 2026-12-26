# YSocial Monitor

> **Optional Linux controls** — [Installation, configuration and command reference](ops/README.md). Start or restart a Screen session, stop the scheduler through YSocial, inspect Ray, and archive experiments. Install separately with `bash ops/install.sh`. Choose an existing Python interpreter, venv, uv, Conda, micromamba, Poetry or a custom launcher. The monitor alone remains read-only.

A terminal dashboard for local YSocial SQLite deployments. Inspect experiment groups, see which clients are advancing, and track the scheduler over SSH. The monitor runs outside the YSocial checkout. It opens the dashboard database in read-only mode and stores its own observations separately.

The dashboard and text snapshots default to English. Set `language = "it"` in the desired profile for Italian, or `language = "en"` for English. Reopen the dashboard after saving. No collector restart is required. Profile files created before 4.0.2 default to English when the option is missing. CLI flags, raw scheduler events, user-defined names and machine-readable CSV/JSON fields stay unchanged.

## Quick start

Use Python 3.11 or newer on Linux, macOS or Linux under WSL. Run these commands from the repository root as the user who can read the YSocial database.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
ysocial-monitor init --database /absolute/path/to/dashboard.db
ysocial-monitor check
ysocial-monitor
```

With pipx, use `pipx install .` instead of creating a virtual environment. The monitor environment can differ from the application environment. For example, with uv:

```bash
uv venv .venv
uv pip install --python .venv/bin/python .
.venv/bin/ysocial-monitor init --database /absolute/path/to/dashboard.db
.venv/bin/ysocial-monitor check
```

For micromamba:

```bash
micromamba create -y -n ysocial-monitor -c conda-forge python=3.12 pip
micromamba run -n ysocial-monitor python -m pip install .
micromamba run -n ysocial-monitor ysocial-monitor init --database /absolute/path/to/dashboard.db
micromamba run -n ysocial-monitor ysocial-monitor run
```

Install from the local source tree. No registry publication is required. No administrator access, HTTP server or GPU is required.

## Profiles and discovery

`init` refuses to overwrite an existing profile. Without `--database`, it searches `YSOCIAL_HOME` if set, otherwise the working directory and `~/YSocial`. Each location is checked for `y_web/db/dashboard.db`, `db/dashboard.db` and `dashboard.db`, in that order. Explicit paths take precedence. The default profile can also run without an initialization file if discovery succeeds.

```bash
ysocial-monitor --profile study init --database /absolute/path/to/dashboard.db
ysocial-monitor profiles
ysocial-monitor --profile study check
ysocial-monitor --profile study run
```

Use one profile per database. Run separate terminals for simultaneous views. The monitor rejects a state database already associated with a different source path. It cannot detect replacement of the source at the same path. Use a new profile when replacing a database.

| Item | Default location |
| --- | --- |
| Configuration | `~/.config/ysocial-monitor/<profile>.toml` |
| Metrics, lock and view state | `~/.local/state/ysocial-monitor/<profile>/` |
| Experiments | sibling of the dashboard's `db` directory |

The program honors absolute `XDG_CONFIG_HOME` and `XDG_STATE_HOME`. Use a private local state directory (mode 0700). See [profile options](examples/profile.example.toml). Paths must be absolute or start with `~/`. Restart the collector and UI after editing a profile.

## Commands

| Command | Behavior |
| --- | --- |
| `run` | Start the interactive dashboard and sample until exit, or follow the running collector |
| `collect` | Keep sampling in the foreground without a UI |
| `attach` | Read the collector cache without starting a collector |
| `sample` | Write one sample to the local history when no collector owns the lock |
| `snapshot` or `--once` | Print a sample, using the existing collector if running |
| `snapshot --cached` | Print only a previously saved sample |
| `snapshot --format json` | Export a timestamp and selected fields |
| `snapshot --format csv` | Export selected fields as a table |
| `check` | Validate the source query and optional archive mount |

JSON and CSV omit names, paths, models, PIDs and logs. They still contain experiment IDs, metrics and statuses. The fraction ranges from 0 to 1, ETA is in seconds, speed in estimated rounds per minute, and size in bytes. Null indicates missing information. Text output includes names.

For SSH, install and run the tool on the machine hosting the SQLite database. Use an existing SSH config alias, for example `ssh -t research-host 'ysocial-monitor --profile study attach'`. If necessary, specify the executable's absolute path. Avoid SQLite on network filesystems. No credentials belong in profiles.

### Optional Linux user service

The [systemd template](examples/ysocial-monitor@.service) assumes a pipx executable under `~/.local/bin`. Adjust `ExecStart` in your local copy if necessary. Initialize and check the profile before enabling the unit.

```bash
mkdir -p ~/.config/systemd/user
cp examples/ysocial-monitor@.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ysocial-monitor@study.service
ysocial-monitor --profile study attach
journalctl --user -u ysocial-monitor@study.service -n 40
```

User services depend on the lifetime of the user manager. To stop collection, run `systemctl --user disable --now ysocial-monitor@study.service`. Uninstall with the package manager used for installation. Review the private profile and history separately before removing either.

## Dashboard

Use a UTF-8 terminal, preferably at least 120 columns by 32 rows.

| Key | View |
| --- | --- |
| 1 | Overview grouped by execution state |
| 2 | Running simulations, throughput and estimated completion |
| 3 | Scheduler, active capacity and queue projections |
| 4 | Completed, stopped and failed experiments still in the source |
| 5 | Machine resources and optional probes |
| 6 | Local storage and optional archives |
| 7 | Alerts |
| 8 | Recent scheduler log entries when enabled |

Each session starts with running groups expanded and all other groups collapsed. Group headers remain visible. Manual choices survive refreshes and tab changes until you quit. Newly encountered groups follow the same defaults.

Use arrows or Page Up/Down to navigate, Enter for details, Space to fold a group, **c/e** to collapse/expand, **g** to change grouping, **s** to sort, **/** to search, **f** to filter alerts, **m** for compact rows, **t** for theme, **p** to pause display, **r** to reread the cache, **Esc** to return, **?** for help and **q** to quit. The collector continues while the display is paused.

## Compatibility and interpretation

The supported backend is SQLite with YSocial tables `exps`, `client` and `client_execution`. The current query and the synthetic fixture in [tests/smoke.py](tests/smoke.py) define the required columns. The scheduler tables, scheduler logs and `exp_stats` are optional. Missing scheduler tables produce an inactive plan. For incompatible columns, check the schema before using the tool. There are no automatic migrations of the source. A source in WAL mode may need readable SQLite sidecars and directory access.

- The newest execution per client wins. A disabled LLM flag overrides default model names. A simulation may have multiple clients, but is counted once.
- Progress uses experiment rounds divided by the largest expected client round count, assuming a shared clock. The fallback averages simulated days and hours assuming day zero and 24 hours per day. Only completed experiments show 100%.
- ETA uses recent progress after at least two intervals and 60 seconds. A new execution, a regression or a long gap resets the window. An unchanged dashboard is a signal to investigate, not proof of failure. The default stall threshold doubles for LLM or unknown models.
- The scheduler groups unfinished entries in configured order. Multiple assignments are displayed once using the first incomplete group. Queue estimates assume current capacity and filling policy. They use observed durations over the last day or extrapolate from active jobs. Past groups can contribute to the displayed aggregate. Launch delays, retries and changes in capacity can move the actual finish time.
- Sampling defaults to 30 seconds, with a 3-second UI refresh and 14-day metric retention. Durations begin at observation time. No backfill is performed.
- GPU metrics require NVIDIA's local utility. Ray workers are estimated from process names. Process listings, scheduler log capture and Ollama requests are off by default. To enable Ollama use an explicit loopback URL such as `http://127.0.0.1:11434`. The probe reads `/api/ps` without proxies or redirects.
- Optional archive monitoring expects `experiments/<folder>/database_server.db` references and an absolute archive root containing matching directories. Configure a mount and optionally a filesystem UUID on Linux for mount validation. An optional retirement directory can contain `<folder>/receipt.json`. Service and timer names refer to system units. Storage status is advisory. No files are moved or deleted. Disk usage scans can add I/O.
- Linux has the most complete system probes. Other Unix systems may omit process, GPU, shared memory or service metrics. Native Windows and PostgreSQL are not supported.

## Development

```bash
python -m pip install -e .
python tests/smoke.py
python tests/smoke.py --ui
python -m pip wheel --no-deps . -w dist
```

Tests create temporary synthetic databases, exercise the CLI and check that dashboard contents stay unchanged. The UI test uses the Textual pilot. The bundled GitHub Actions workflow runs tests on Linux and macOS.

See [SECURITY.md](SECURITY.md) before sharing logs, screenshots or exports. Decide on a distribution license before publishing releases.
