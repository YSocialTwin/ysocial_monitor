# Changelog

## 4.14.0

- Load and unload the web interface of experiments from the app: `POST /api/v1/experiments/<id>/frontend`, only with
  the profile option `frontend_control = true` (off by default), for administrators and, on the experiments they see,
  researchers. It changes the experiment's status in the dashboard database, as YSocial's "Activate" toggle does.

## 4.13.0

- `GET /api/v1/access`, for the app: the experiments whose web interface is loaded, with the addresses to
  open them and, when self-registration offers them, to sign up. Visibility follows the account.

- Documentation site for the monitor and the Android app, in English and Italian (GitHub Pages).
- README: the Android app and the documentation site; banner in the colour of the site.

## 4.12.2

- Parameters by subject: for an experiment without LLM agents, what concerns language models and agent memory
  is left out, on the server and on the clients; YSocial writes default values there that are not used.

## 4.12.1

- Parameters by subject: archetypes are shown from the clients only, stress and reward from the server only,
  so that a copy that is not obeyed no longer seems to contradict the one that is.

## 4.12.0

- The configuration of an experiment is also given arranged by subject, with readable names and the form that suits
  each setting (`highlights`, `components`); logs and backups are no longer listed among its files.

## 4.11.0

- Statistics: the degree distributions at any day (`?at=`), every fitted distribution in a table, counts that can be read per agent, and the network hour by hour, computed only on request (`"hourly": true`).
- Sensitivity (`GET /api/v1/stats/sensitivity`): which settings differ between configurations and how visibility changes with them.
- Parameters and files of an experiment (`GET /api/v1/experiments/<id>/config`), with addresses, paths, e-mails and keys taken out; databases and logs are never sent. Off unless the profile says `show_config = true`.

## 4.10.1

- Computations waiting or running go on after the service restarts (`jobs.json` in the profile's state); they were lost.
- The computation over all the copies is shown, cancelled and not asked twice from whichever copy is on screen.
- What was last read of an experiment or of its copies is kept and sent at once, and read again in the background: the page opened from a notification no longer stays empty. A finished computation, and the list of what has statistics, are read before it is said to be over.
- Reading the copies as one looks only at them, not at every experiment.
- The log of the service says, copy by copy, what was computed and what was not.

## 4.10.0

- Two remedies for a YSocial web interface that stopped answering, asked from the app (`web_restart = true`): close the stuck connections of its port, or restart its process alone, leaving the simulations running. Both work through systemd units written by `web-restart --units`; the API itself runs nothing.
- Command `ysocial-monitor web-restart` to do the restart from the server.

## 4.9.0

- The computations asked through the API are listed (`GET /api/v1/jobs`) and can be cancelled, waiting or running (`POST /api/v1/experiments/<id>/stats/cancel`).
- The last errors of an experiment's logs (`GET /api/v1/experiments/<id>/errors`), with paths, addresses and keys taken out. Off unless the profile says `log_errors = true`.

## 4.8.1

- With many experiments, finding the copies could take longer than it was allowed to, start over at every request and keep the machine busy. It is now done on the side at low priority, a part at a time, and saved: the API prepares the list when it starts and refreshes it every 5 minutes, and requests get it at once, with `pending` while there is more to read.

## 4.8.0

- Export of the data behind the charts, at full resolution and as CSV: `ysocial-stats export ID [--all]` and `GET /api/v1/experiments/<id>/export`.

## 4.7.0

- Copies of one configuration, recognised as SimulationShelf does, can be read as one: median with interquartile range (minimum and maximum below 4 copies), by the plugin's own functions. `ysocial-stats copies`, `show ID --all`, `compute ID --all`; `scope=group` and `GET /api/v1/stats/experiments` in the API.

## 4.6.1

- While a computation runs, the statistics requests that follow it get the last reading and the progress, without starting the plugin each time: on a busy machine those reads could outlast the app's timeout.

## 4.6.0

### Added
- Statistics carry everything SimulationShelf draws for one simulation: the population, activity over time, totals per agent per day, errors and LLM usage, how the type of degree distribution changes, recommendations per content and per author, posts recommended per day, the median C by band of visibility and the null model.
- `ysocial-stats compute --null-model`, and `"null_model": true` in `POST .../stats`, compute the test against chance, which is slow and only runs when asked.
- New block types `bars` and `compute`; charts may name the values of an axis (`x_categories`, `y_categories`) and have `step`, `marker` and `bound` series.

### Fixed
- Statistics: the note on how much of the recommendations the logs cover showed a wrong percentage, also when they cover them all.
- Statistics: actions of forum, photo sharing, messaging, dating, creator and recruiting platforms are named in words.

## 4.5.1

### Fixed
- Statistics: the Python of YSocial is also found when it is started with a bare `python` from a conda or virtual environment, or under another program name from the YSocial folder. The error lists the interpreters tried.

## 4.5.0

### Added
- `ysocial-stats check|show|compute`: the statistics of an experiment (overview, network, visibility), computed by the [SimulationShelf](https://github.com/YSocialTwin/SimulationShelf) plugin installed in YSocial and kept in the store the plugin itself reads.
- API: `GET /api/v1/experiments/<id>/stats` returns them as sections of figures, charts and comments in English or Italian; `POST` asks for their computation, one at a time, only with `stats_compute = true`.
- Without the plugin, which is optional, statistics are not offered and nothing else changes.
- Status carries `stats` and `stats_compute`. New profile options: `stats_plugin`, `stats_python`, `stats_compute`.

## 4.4.1

### Fixed
- API: answers are gzip-compressed when the client accepts it and have 60 s to be sent, so that a phone on a slow link no longer gets `The write operation timed out`.

## 4.4.0

### Added
- API: each experiment carries `platform_type` and `simulator_type`; the status carries `web_url`, so clients can show the platform and link to YSocial.

## 4.3.0

### Fixed
- A momentary 0% reading no longer resets speed and ETA, shows a false `STARTING` or spikes the trend.
- macOS: archiving waits up to ten seconds for files held open for a moment, and names the processes that keep them open.
- The installer checks for conflicting commands before installing anything, instead of stopping halfway.
- Upgrades reuse the interpreter of the existing installation when it is no longer on `PATH`.

### Added
- `serve`: optional read-only HTTP API with per-device tokens and optional TLS, and `token add|list|revoke`.
- Sign-in with YSocial e-mail and password over HTTPS (`api_login`), exchanged for an expiring token, with the same experiment visibility as YSocial; `token add --user`; `cert`.
- `ysocial-update`: pulls the checkout and reinstalls the monitor, commands and aliases.
- README table of the operations commands.
- Restart counter per experiment, with an alert (`restart_alert`); the speed trend now spans restarts.
- Optional check of the YSocial web interface (`web_url`, `web_timeout`).
- Enter on an alert opens its experiment.
- macOS support for all operations commands (APFS archive, launchd agent).
- `install.sh`: installs the monitor, the 14 commands and the bash/zsh aliases; end-to-end tests on Linux and macOS.
- README aligned with the YSocial repository family, with banner (`docs/banner.png`, generated by `scripts/make_banner.py`) and [dashboard reference](docs/dashboard.md).
- GPL-3.0-only `LICENSE`, `.gitignore` and the GitHub Actions test workflow.
- Operations profile options `screen_bin`, `archive_dir`, `archive_reserve_gib` and `archive_grace_minutes`; the installer accepts `YSOCIAL_OPS_PYTHON`. Defaults keep the previous behaviour.

### Changed
- Experiment sizes are measured every `storage_minutes` on a separate thread, no longer at every sample.
- Experiment names use the available width and are shortened in the middle; slow runs are highlighted.
- JSON and CSV exports include `restarts`.
- Storage messages no longer assume a particular disk technology.
- The package version is defined once, in `ysocial_monitor.__version__`.

## 4.2.0

- First public release of the terminal dashboard, metrics collector and optional Linux operations scripts.
