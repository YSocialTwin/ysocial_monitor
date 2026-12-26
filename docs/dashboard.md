# Dashboard reference

Installation, commands and profile options are in the [README](../README.md).

## Views

| Key | View |
| --- | --- |
| 1 | Overview grouped by execution state |
| 2 | Running simulations, throughput and estimated completion |
| 3 | Scheduler, active capacity and queue projections |
| 4 | Completed, stopped and failed experiments still in the source |
| 5 | Machine resources and optional probes |
| 6 | Local storage and optional archives |
| 7 | Alerts |
| 8 | Recent scheduler log entries, when enabled |

## Keys

| Key | Action |
| --- | --- |
| Arrows, Page Up/Down | Navigate (Tab moves to the next view) |
| Enter / Esc | Open details (also from an alert) / return |
| Space, **c**, **e** | Fold a group, collapse all, expand all |
| **g** / **s** | Change grouping / sorting |
| **/** / **f** | Search / show only alerts |
| **m** / **t** | Compact rows / theme |
| **p** / **r** | Pause the display / reread the cache |
| **?** / **q** | Help / quit |

Each session starts with running groups expanded and the others collapsed. Manual choices survive refreshes and tab changes until you quit. The collector continues while the display is paused.

## Exports

JSON and CSV omit names, paths, models, PIDs and logs. They still contain experiment IDs, metrics, restart counts and statuses: `frac` ranges from 0 to 1, `eta` is in seconds, `speed` in estimated rounds per minute, size in bytes; null means missing information. Text output includes names. Exported field names stay the same in every interface language.

## Compatibility and interpretation

The supported source is SQLite with the YSocial tables `exps`, `client` and `client_execution`; the synthetic fixture in [tests/smoke.py](../tests/smoke.py) defines the required columns. Scheduler tables, scheduler logs and `exp_stats` are optional: without scheduler tables the plan is shown as inactive. The source is never migrated. A source in WAL mode may need readable SQLite sidecar files and directory access. Avoid SQLite on network filesystems.

- The newest execution per client wins. A disabled LLM flag overrides default model names. A simulation with several clients is counted once.
- Progress is the number of experiment rounds divided by the largest expected client round count, assuming a shared clock. The fallback averages simulated days and hours, assuming day zero and 24 hours per day. Only completed experiments show 100%.
- ETA uses recent progress after at least two intervals and 60 seconds. A new execution, a regression or a long gap resets the window. An unchanged dashboard is a signal to investigate, not proof of failure. The stall threshold doubles for LLM or unknown models.
- The scheduler view groups unfinished entries in configured order; an experiment assigned more than once is shown in its first incomplete group. Queue estimates assume the current capacity and filling policy and use durations observed over the last day, or extrapolate from active jobs. Launch delays, retries and capacity changes can move the actual finish time.
- A restart (`↻`) is a server or client of an unfinished experiment coming back with a different PID, including manual relaunches; changes within two minutes (or two intervals) count once. Counting starts when the collector first sees the run, and restarts that happen while it is not running count at most once. Remote experiments are not tracked. The trend spans restarts, while speed and ETA use only the current execution.
- With `web_url` set, each sample sends one GET to that address, without proxies, redirects or credentials. Any answer below HTTP 500 counts as responding. The header shows the latency (`Web 240ms`) or `Web DOWN`, followed by the failures of the last hour (`3✗`); the Resources view has the trend.
- Sampling defaults to 30 seconds, with a 3-second UI refresh and 14 days of metric history. Durations start when observation starts; nothing is backfilled.
- GPU metrics need NVIDIA's `nvidia-smi`. Ray workers are estimated from process names. Process listings, scheduler logs and Ollama requests are off by default. To enable Ollama set an explicit loopback URL such as `http://127.0.0.1:11434`; the probe reads `/api/ps` without proxies or redirects.
- Archive monitoring expects `experiments/<folder>/database_server.db` references and an absolute archive root with matching folders. A mount point and, on Linux, a filesystem UUID can be set for validation. An optional retirement folder can hold `<folder>/receipt.json`. Service and timer names refer to system units. Storage status is advisory: the monitor moves and deletes nothing. Sizes are measured with `du` every `storage_minutes` on a separate thread, so they can lag behind; one-off `snapshot` and `sample` measure inline.
- Other Unix systems than Linux may omit process, GPU, shared memory or service metrics.

## Background collector (Linux, systemd)

The [service template](../examples/ysocial-monitor@.service) expects the executable in `~/.local/bin` (as installed by pipx); adjust `ExecStart` in your copy otherwise. Initialize and check the profile first.

```bash
mkdir -p ~/.config/systemd/user
cp examples/ysocial-monitor@.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ysocial-monitor@study.service
ysocial-monitor --profile study attach
journalctl --user -u ysocial-monitor@study.service -n 40
```

User services live as long as the user manager. To stop collecting, run `systemctl --user disable --now ysocial-monitor@study.service`. Uninstall with the package manager you used; review the private profile and history before removing them.
