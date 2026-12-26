# Linux controls for YSocial

[← ysocial_monitor](../README.md)

**These tools can stop jobs and move or delete data.** Read [SECURITY.md](../SECURITY.md) first.

These optional tools run alongside a **local source checkout** with SQLite. The dashboard package is independent. Installing the wheel alone provides only the monitor. This directory also works without the monitor. Bash commands and documentation use English names. The stop and storage diagnostics are mostly in Italian; the profile's `language` option applies to the monitor only.

## 1. Prepare one dedicated application account

Use Linux with /proc, GNU Screen (at /usr/bin/screen unless `screen_bin` says otherwise), Bash, Python 3.11+ with SQLite (the system one by default), and an existing Python runtime with YSocial dependencies. On recent Ubuntu run as an administrator:

    sudo apt install python3 screen lsof util-linux

Use the application's unprivileged account for the rest. The application must support y_social.py -e, --host, --port and --no_notebook. Use the checkout's y_web/db/dashboard.db and y_web/experiments layout. External YSOCIAL_HOME, remote Ray clusters, containers, reverse proxies and multiple checkouts per account are outside this launcher’s scope.

From the root of this repository:

    bash ops/install.sh
    nano ~/.config/ysocial-ops/control.toml
    export PATH="$HOME/.local/bin:$PATH"

The scripts run with `/usr/bin/python3`; if that is older than 3.11, choose another interpreter with `YSOCIAL_OPS_PYTHON=/absolute/path/to/python3 bash ops/install.sh`. Persist the PATH line in ~/.bashrc if needed. The installer preserves existing configuration, refuses conflicting commands and installs no services. For upgrades, stop existing jobs in a maintenance window, back up the profile and old commands, and rerun the installer. Remove stale aliases from shell startup files before opening a fresh shell. Check resolution with:

    type -a ysocial ysocial-stop ysocial-monitor

For machines with older launchers, use `bash ops/install.sh --side-by-side` to install executables under ~/.local/lib/ysocial-ops/bin. Set `YSOCIAL_SIDE_BY_SIDE=1` before sourcing aliases. This shares the new control profile and Python modules with standard installation. The supplied timer targets the standard installation only.

Set checkout to the absolute source directory. Use a simple unique screen name, a private ray_tmp directory and a free port above 1023. Keep the loopback host unless you intend to expose the app on a specific local IPv4 interface. Changing the host does not configure a firewall or restrict Ray. No secrets go in this file. Keep permissions at 0600. The optional monitor profile is documented in the [main README](../README.md#configuration).

| Option | Default | Meaning |
|---|---|---|
| `checkout` | `"~/YSocial"` | YSocial source directory |
| `launcher` | `[".venv/bin/python"]` | Command up to and including Python |
| `host`, `port` | `"127.0.0.1"`, `8080` | Address of the dashboard |
| `screen` | `"ysocial_run"` | Screen session name |
| `screen_bin` | `""` (`/usr/bin/screen`) | GNU Screen executable |
| `ray_tmp` | `"~/tmp"` | Private Ray temporary directory |
| `archive_mount`, `archive_uuid` | `""` | Archive filesystem; blank disables archiving |
| `archive_dir` | `"YSocial"` | Folder on the mount holding `experiments/` and `staging/` |
| `archive_reserve_gib` | `100` | Free space kept beyond the transfer size |
| `archive_grace_minutes` | `30` | How long the local original is kept before cleanup (minimum 5) |

### Select the application runtime

Use one launcher line in ~/.config/ysocial-ops/control.toml. The list specifies the command up to and including Python. Each entry is one argument. The default uses an existing .venv in the checkout. The installer does not create, update or activate application environments.

| Existing environment | TOML example |
|---|---|
| venv or virtualenv | `launcher = [".venv/bin/python"]` |
| Specific interpreter | `launcher = ["/opt/study/bin/python"]` |
| uv project with installed dependencies | `launcher = ["uv", "run", "--no-sync", "python"]` |
| Conda by name | `launcher = ["conda", "run", "--no-capture-output", "-n", "study", "python"]` |
| Conda by prefix | `launcher = ["conda", "run", "--no-capture-output", "-p", "/opt/envs/study", "python"]` |
| micromamba | `launcher = ["micromamba", "run", "-n", "study", "python"]` |
| Poetry | `launcher = ["poetry", "run", "python"]` |
| Custom executable wrapper | `launcher = ["~/.local/bin/study-python"]` |

For micromamba set `mamba_root = "~/micromamba"` to your actual prefix if needed. The 4.1 profile with micromamba, mamba_root and environment still works when launcher is absent. Leave it unchanged until old jobs are stopped. Use absolute paths to real executables if sudo, Screen or a service has a different PATH. Shell aliases and shell functions are unavailable. Paths starting with ~/ use the application user's home. Relative executable paths containing a slash start at checkout. Only use trusted launchers. Arguments are passed directly without shell interpolation.

For site-specific environment setup, point launcher at a private executable script such as:

    #!/bin/bash
    set -eu
    source /opt/study/setup.sh
    exec /opt/study/bin/python "$@"

The wrapper must run in the foreground, preserve the working directory, STY, YSOCIAL_OPS_PROFILE and RAY_TMPDIR, pass arguments unchanged and support Python -c. The launcher appends y_social.py and the application flags. The example runs CPython. Managers that daemonize, rename Python processes or filter inherited variables may prevent identification. A profile tag identifies the launch configuration alongside working directory, account and Screen checks. Stop all current jobs before changing launcher, checkout, host, port, session name or temporary directory.

    ysocial-start --check

This executes the configured launcher with a small Python probe and prints the interpreter and environment prefix. It does not launch YSocial or Screen. A manager may perform its own setup. Verify the paths before starting. Restart also runs this probe before stopping the current application. It cannot validate application dependencies or guarantee a successful restart.

### Optional Bash aliases

Executables work in scripts without aliases. In interactive Bash, source the installed aliases as the same user:

    source ~/.local/lib/ysocial-ops/aliases.bash

For a separate administrator login, copy ops/aliases.bash from the reviewed repository to the administrator's own ~/.config/ysocial-ops/aliases.bash. Add these lines to that administrator's ~/.bashrc, substituting the application account:

    YSOCIAL_ACCOUNT=appuser
    source ~/.config/ysocial-ops/aliases.bash

This uses sudo as the service account. No sudoers change is included. For automation invoke the executable directly as that user. The monitor retains its own entry point.

## 2. First run

    ysocial-start
    ysocial-status
    ysocial-stop --probe-login
    ysocial-stop --test-login
    ysocial-stop --dry-run

Start requires a free session and port. It launches Python through the configured launcher with -e and --no_notebook and checks the listening process. On timeout inspect screen -ls before retrying. Login testing uses interactive prompts. No credentials are saved by the scripts. Test first with disposable experiments.

| Command | Effect |
|---|---|
| ysocial or ysocial-start | Launch detached Screen |
| ysocial-status or ysocial-stop --status | Inspect scheduler, jobs, listener and Ray |
| ysocial-stop --backup | Verified dashboard-only SQLite backup under ~/.local/share/ysocial-stop/backups |
| ysocial-stop --native-info | Print selected functions from the checkout |
| ysocial-stop | When scheduled, confirm STOP to request /admin/schedule/stop. Check state, close the app and handle associated Ray processes |
| ysocial-stop --wait-native | Wait for the operator to stop jobs through the web dashboard |
| ysocial-restart | Start only after stop succeeds, with a new session and port check |
| ysocial-stop --help | Timeouts and advanced recovery options |

Native scheduler stop can reset the current group and mark jobs manual_stop. Resumption depends on YSocial. A dashboard backup excludes experiment files. Keep separate backups and review disk usage. If authentication fails or other jobs are active, prefer --wait-native. For orphan recovery after the dashboard is idle, inspect ysocial-stop --dry-run --cleanup --stop-jobs before considering ysocial-stop --cleanup --stop-jobs. This last command sends termination signals and can interrupt jobs. Use --previous with the exact previous Screen ID to limit recovery. Never retry an uncertain web POST blindly.

## 3. Optional online archive

Leave archive settings empty to disable. Use a separate mounted, writable ext4 filesystem and local storage supporting renameat2 and inotify. As the service user set a shell variable to the actual mount:

    volume=/path/to/mount
    findmnt -n -o TARGET,UUID,FSTYPE,OPTIONS --mountpoint "$volume"

Confirm the expected disk **before creating directories**. Have an administrator create the following private directories if the mount root is not writable by the application account. They must belong to that account.

    install -d -m 700 "$volume/YSocial" "$volume/YSocial/experiments" "$volume/YSocial/staging"

Replace `YSocial` in these paths with your `archive_dir` if you changed it.

Set archive_mount to the mount point and archive_uuid to the reported filesystem UUID. The original experiment directory and ~/.local/share/ysocial-retired must share a filesystem. The destination disk must keep `archive_reserve_gib` (100 GiB by default) free beyond the transfer size. Choose a completed disposable ID, here 42:

    ysocial-storage
    ysocial-archive-preview 42
    ysocial-archive 42 --apply
    ysocial-verify 42
    ysocial-cleanup 42 --apply
    ysocial-restore 42 --apply

ysocial-preview is another preview alias. ysocial-online exposes the underlying preview, archive, verify, cleanup, restore and cycle subcommands. Omitting the ID from archive or cleanup targets all eligible entries. Restore requires an ID. Transfers and reclamation require --apply. Default inactivity is 30 minutes, minimum --min-age 5. Only completed local experiments with unambiguous completed clients and eligible groups qualify. Scheduled items are excluded during an active schedule. A transfer leaves a symlink and retains the original locally. Cleanup waits at least `archive_grace_minutes` (30 by default) and checks both copies before deleting that original. Restore requires cleanup of the retained copy first. Restore keeps the archive copy, so rearchiving the same ID requires manual review of the existing destination.

Do not reopen or edit the selected experiment during transfer. File checks and change watches cannot guarantee safety against concurrent writers. Keep independent backups. On mismatch or a missing receipt inspect both copies, staging and the retired directory. Never delete them automatically.

### Optional user timer

Only after a successful manual test. This enables bulk transfers **and cleanup** every 15 minutes. Disable any earlier timer first. Run in a login session with a working systemd user manager:

    mkdir -p ~/.config/systemd/user
    install -m 644 ops/ysocial-online.{service,timer} ~/.config/systemd/user/
    systemctl --user daemon-reload
    systemctl --user enable --now ysocial-online.timer
    systemctl --user list-timers ysocial-online.timer
    ysocial-archive-log

The timer follows the lifetime of the user manager. Run journalctl --user -u ysocial-online.service directly from that user's session if sudo lacks a user journal. To disable:

    systemctl --user disable --now ysocial-online.timer
    systemctl --user is-active ysocial-online.service

Wait for any active transfer to finish. To uninstall, remove only the installed commands listed in aliases.bash, the two copied units and ~/.local/lib/ysocial-ops. Remove any shell startup lines. Keep profiles, backups, live symlink targets and retained copies until separately reviewed.
