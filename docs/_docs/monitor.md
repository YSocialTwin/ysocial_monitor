---
title: "Terminal dashboard"
subtitle: "What runs on the server, also over SSH."
permalink: /monitor/
tabs: true
---

{% include shot.html file="term-overview" caption="Overview: experiments grouped by state, with progress, speed and estimated end (invented data)." %}

## What it shows

- Experiments by state (running, scheduled, completed, stopped, failed) with progress, throughput and ETA
- The scheduler: active capacity and projections for the queue
- Alerts for stalled, slow, failed or inconsistent runs and for low disk space
- CPU, RAM and disks, with optional GPU, Ray, process and Ollama probes
- Named profiles, one for each database

## Commands

| Command | What it does |
|---|---|
| `ysocial-monitor` | Dashboard; samples until you quit, or follows the running collector |
| `ysocial-monitor collect` | Keep sampling without a UI |
| `ysocial-monitor attach` | Show what the collector saved |
| `ysocial-monitor snapshot --format json` | Print one sample for scripts (also csv) |
| `ysocial-monitor check` | Verify database and archive |
| `ysocial-monitor profiles` | List the profiles |
| `ysocial-monitor serve` | Publish the last sample for the app |

Add `--profile NAME` before the command to use a profile other than `default`. On a remote machine, use your own SSH alias:

```bash
ssh -t research-host 'ysocial-monitor --profile study attach'
```

## Keys

| Key | Action |
|---|---|
| **1 – 8** | Overview, live, scheduled, history, resources, storage, alerts, log |
| **Enter / Esc** | Open details / go back |
| **Space, c, e** | Fold a group, collapse all, expand all |
| **g / s** | Change grouping / sorting |
| **/ · f** | Search · alerts only |
| **m / t** | Compact rows / theme |
| **p / r** | Pause / reload |
| **? / q** | Help / quit |

{% include shot.html file="term-live" caption="The Live view (key 2)." %}

## Reading the numbers

- **Progress** is the number of rounds done over the rounds expected. Only completed experiments show 100%.
- **ETA** needs at least two samples and 60 seconds; a restart or a long gap resets it.
- **↻** counts restarts seen by the collector while it was running.
- An unchanged run is a signal to look into, not proof of failure.

The full reference, with export fields and the estimation rules, is in [docs/dashboard.md](https://github.com/YSocialTwin/ysocial_monitor/blob/main/docs/dashboard.md).
