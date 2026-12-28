---
title: "YSocial Monitor"
subtitle: "Follow your YSocial simulations from a terminal and from your phone, without touching them."
permalink: /
tabs: false
---

<div class="ys-hero2">
  <div class="t"><img src="{{ site.baseurl }}/assets/images/screens/term-overview-s.webp" alt="Terminal dashboard with running, queued and completed experiments"></div>
  <div class="p"><img src="{{ site.baseurl }}/assets/images/screens/app-home-s.webp" alt="App home with counts and alerts"></div>
</div>
<div class="ys-buttons"><a class="main" href="{{ site.baseurl }}/install-server/">Install on the server</a><a href="{{ site.baseurl }}/connect/">Connect the phone</a><a href="{{ site.baseurl }}/app/">See the app</a></div>

A simulation of [YSocial](https://y-not.social) can run for days. **YSocial Monitor** answers, at any time and from anywhere, the
questions you would otherwise answer by opening logs: *is it still advancing? when will it end? did something fail? is the machine
full?* It is made of two parts:

- **[ysocial_monitor](https://github.com/YSocialTwin/ysocial_monitor)** runs on the machine of YSocial: a collector, a terminal dashboard and, if you want, a small API.
- **[ysocial_monitor_app](https://github.com/YSocialTwin/ysocial_monitor_app)** is the Android app that reads that API.

{% include lab.html name="flow" %}

## What you get

<div class="ys-grid">
  <div class="ys-card"><h3>At a glance</h3><p>Experiments by state, progress, speed and estimated end; scheduler and queue. <a href="{{ site.baseurl }}/monitor/">Dashboard</a></p></div>
  <div class="ys-card"><h3>Warned in time</h3><p>Stalled, slow, failed or restarting runs, low disk, web interface down. <a href="{{ site.baseurl }}/app/">Notifications</a></p></div>
  <div class="ys-card"><h3>Results while it runs</h3><p>Charts of network, population and visibility, comparisons and copies, with the SimulationShelf plugin. <a href="{{ site.baseurl }}/statistics/">Statistics</a></p></div>
  <div class="ys-card"><h3>How it was set up</h3><p>Parameters of server and clients, ordered by subject, without secrets. <a href="{{ site.baseurl }}/app/">App</a></p></div>
  <div class="ys-card"><h3>Safe by construction</h3><p>The source database is read-only; the app cannot start or stop simulations. <a href="{{ site.baseurl }}/security/">Security</a></p></div>
  <div class="ys-card"><h3>English and Italian</h3><p>Dashboard, app and this site, with light and dark theme. <a href="{{ site.baseurl }}/configuration/">Configuration</a></p></div>
</div>

## Where to start

<ol class="ys-steps">
  <li><h3>Install the monitor</h3><p>One script on the machine that runs YSocial.</p><small><a href="{{ site.baseurl }}/install-server/">10 min</a></small></li>
  <li><h3>Publish it on the VPN</h3><p>Certificate or token, then one command.</p><small><a href="{{ site.baseurl }}/connect/">10 min</a></small></li>
  <li><h3>Install the app</h3><p>An APK from the latest build.</p><small><a href="{{ site.baseurl }}/install-app/">5 min</a></small></li>
  <li><h3>Tune it</h3><p>Thresholds and optional features.</p><small><a href="{{ site.baseurl }}/configuration/">when needed</a></small></li>
</ol>

> **It watches, it does not drive.** The only things the app can ask of the server, each off until you enable it, are the
> computation of statistics and unblocking the YSocial web interface.
{: .ys-note}
