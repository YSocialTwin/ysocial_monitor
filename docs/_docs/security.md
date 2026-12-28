---
title: "Security and privacy"
subtitle: "What is read, what leaves the server, what stays on the phone."
permalink: /security/
tabs: false
---

## On the server

- The dashboard database is opened **read-only**; observations are stored apart, in private files.
- No port is opened unless you start `serve`, and it refuses to listen on all interfaces.
- Tokens are stored as SHA-256 hashes; passwords are checked against YSocial and never stored. Repeated failures are blocked.
- Answers hold experiment, group, client and model names, but no paths, process IDs or logs (logs and configuration only if you enable them, filtered).

## On the phone

- Tokens are encrypted with an Android Keystore key and excluded from backups.
- Cached data, widgets and notifications show experiment names, possibly on the lock screen.
- Lost phone: `ysocial-monitor token list` and `token revoke`, or change the YSocial password.

## Good practice

- Use a VPN and HTTPS; never publish the port on the Internet.
- Run everything with a dedicated unprivileged account.

Details: [monitor](https://github.com/YSocialTwin/ysocial_monitor/blob/main/SECURITY.md) · [app](https://github.com/YSocialTwin/ysocial_monitor_app/blob/main/SECURITY.md).
