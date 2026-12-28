---
title: "Install the app"
subtitle: "From the build artifact to the first screen."
permalink: /install-app/
tabs: false
goal: "The app on your phone."
needs: "Android 8+ and a GitHub account."
time: "5 minutes"
---

## Get the APK

{% include phone.html file="app-servers" caption="First start" class="ys-phonefig" %}

1. Open the [workflow runs](https://github.com/YSocialTwin/ysocial_monitor_app/actions) (GitHub sign-in needed).
2. Pick the latest successful run and download the `ysocial-monitor-apk` artifact: a zip.
3. Unzip it and open the APK on the phone, allowing installation from that source. Prefer `app-release.apk` when present.

Needs Android 8 or newer, and `ysocial_monitor` 4.5 or newer on the server (the latest is recommended).

## Add the server

**Add server**: a name, the VPN address, the port (8765), then e-mail and password, or a token.

<div class="ys-phones">
{% include phone.html file="app-signin" caption="Sign in" %}
{% include phone.html file="app-certificate" caption="Trust the certificate" %}
{% include phone.html file="app-home" caption="Done" %}
</div>

## Open YSocial from the app

The **↗** button opens the web interface in the browser. The phone must be able to reach it: YSocial listens on `localhost` by default, so start it with `--host` set to the VPN address, or publish it through a proxy. A different address can be typed per server.

## Updating and building

A debug APK has a new signature at every build: uninstall the old one first (saved servers are lost). Release builds signed with your own key update in place; see the [README](https://github.com/YSocialTwin/ysocial_monitor_app#signing).

```bash
git clone https://github.com/YSocialTwin/ysocial_monitor_app.git
cd ysocial_monitor_app
./gradlew assembleDebug      # JDK 17, Android SDK 35
```
