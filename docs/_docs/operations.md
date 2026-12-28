---
title: "Operations commands"
subtitle: "Start, stop, restart and archive YSocial on Linux and macOS."
permalink: /operations/
tabs: false
---

> **Unlike the monitor, these commands can stop jobs and move or delete data.** Test them with disposable experiments first.
{: .ys-note}

| Command | What it does |
|---|---|
| `ysocial / ysocial-start` | Start YSocial in a detached Screen session |
| `ysocial-status` | Scheduler, jobs, port and Ray processes; changes nothing |
| `ysocial-stop` | Back up the database, then stop (asks you to type STOP) |
| `ysocial-restart` | Stop, then start only if the stop succeeded |
| `ysocial-storage` | Preview what can be archived |
| `ysocial-archive [ID] --apply` | Move completed experiments to the archive |
| `ysocial-verify [ID]` | Integrity check of an archived experiment |
| `ysocial-cleanup [ID] --apply` | **Delete** retained originals after the grace period |
| `ysocial-restore ID --apply` | Bring an experiment back |
| `ysocial-update` | Update monitor and commands |

Without `--apply`, archive, cleanup and restore move and delete nothing.

## Set up

```bash
nano ~/.config/ysocial-ops/control.toml   # checkout, launcher, host, port
ysocial-start --check                     # which Python would be used
ysocial-start
ysocial-status
ysocial-stop --dry-run
```

## From an administrator login

If YSocial runs under its own account, give your administrator login the same names, run through `sudo` as that account. Copy `ops/aliases.bash` to `~/.config/ysocial-ops/` and add to `~/.bashrc`:

```bash
YSOCIAL_ACCOUNT=appuser
source ~/.config/ysocial-ops/aliases.bash
```

Launchers, archive disks, timers and platform differences are in the [operations guide](https://github.com/YSocialTwin/ysocial_monitor/blob/main/ops/README.md).
