---
title: "Connect the phone"
subtitle: "Publish the monitor to your devices, safely."
permalink: /connect/
tabs: false
goal: "The app signed in to your server."
needs: "The monitor installed and a VPN."
time: "10 minutes"
---

The phone talks to `ysocial-monitor serve`, which listens on **one** address of the server. The recommended path is a VPN (WireGuard, Tailscale, the one of your institution): never expose the port to the Internet.

{% include lab.html name="connect" %}

## Which sign-in

| | YSocial account | Token |
|---|---|---|
| HTTPS | required | recommended; plain HTTP only inside a trusted VPN |
| What it sees | what that account sees in YSocial (admin, researcher) | everything, or one account with `--user` |
| Revoke | change the password, or wait for expiry | `token revoke NAME` |

## The certificate

{% include phone.html file="app-certificate" caption="First connection: compare and trust" class="ys-phonefig" %}

`ysocial-monitor cert` creates a self-signed certificate. `serve` prints its SHA-256 fingerprint: at the first connection the app shows the one it receives. **Compare them**, then tap Trust: from then on only that certificate is accepted.

## As a permanent service

Copy the template, set `User=` and the path in `ExecStart=` to your account, then enable it:

```bash
sudo cp examples/ysocial-monitor-api@.service /etc/systemd/system/
sudo nano /etc/systemd/system/ysocial-monitor-api@.service
sudo systemctl daemon-reload
sudo systemctl enable --now ysocial-monitor-api@study
```

The endpoints are documented in the [API guide](https://github.com/YSocialTwin/ysocial_monitor/blob/main/docs/api.md).
