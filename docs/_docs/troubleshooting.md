---
title: "Troubleshooting"
subtitle: "From the symptom to the command that explains it."
permalink: /troubleshooting/
tabs: false
---

{% include lab.html name="symptom" %}

## Checks in order

1. **Version**: `ysocial-monitor --version` on the server. New features of the app need a recent monitor.
2. **Collector**: `ysocial-monitor --profile study snapshot --cached` must show a recent sample.
3. **API**: `systemctl status ysocial-monitor-api@study`, same account and profile as the collector.
4. **Network**: VPN on, address and port right, firewall open to the VPN only.

> When you ask for help, do not post your profile, database, logs or addresses: reproduce the problem with invented data. [Issues](https://github.com/YSocialTwin/ysocial_monitor/issues)
{: .ys-tip}
