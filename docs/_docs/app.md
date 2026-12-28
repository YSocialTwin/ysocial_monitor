---
title: "Android app"
subtitle: "The same information, on your phone, with notifications and charts."
permalink: /app/
tabs: true
---

## Follow

Home shows counts, alerts, web interface check, scheduler and group progress. Experiments can be grouped, filtered by state and platform, searched and **followed** with a star, which puts them first.

<div class="ys-phones">
{% include phone.html file="app-home" caption="Home" %}
{% include phone.html file="app-experiments" caption="Experiments" %}
{% include phone.html file="app-detail" caption="One simulation" %}
{% include phone.html file="app-resources" caption="Resources" %}
{% include phone.html file="app-dark" caption="Dark theme" %}
</div>

## Alerts and notifications

Alerts can be marked as read. Android notifications report problems, finished simulations and statistics that are ready, about every 15 minutes (more often while a computation you asked for runs); they are not push messages. Errors of the app itself are listed in the same Alerts page.

<div class="ys-phones">
{% include phone.html file="app-alerts" caption="Alerts" %}
{% include phone.html file="app-notifications" caption="Notifications" %}
{% include phone.html file="app-errors" caption="Errors from the logs" %}
{% include phone.html file="app-web" caption="Unblock the web interface" %}
</div>

## Understand

With SimulationShelf, each experiment has statistics, comparisons between configurations and medians over copies; charts and data can be shared. <a href="{{ site.baseurl }}/statistics/">Statistics</a>

<div class="ys-phones">
{% include phone.html file="app-stats" caption="Overview" %}
{% include phone.html file="app-network" caption="Network" %}
{% include phone.html file="app-compare" caption="Comparison" %}
{% include phone.html file="app-share" caption="Sharing" %}
</div>

## Check the setup

**Parameters and files** shows how an experiment was set up: a page for the server and one for each client, by subject, with search. Passwords, keys, addresses and paths are removed on the server.

<div class="ys-phones">
{% include phone.html file="app-config" caption="Parameters" %}
{% include phone.html file="app-config-actions" caption="Daily rhythm and actions" %}
</div>

## On the home screen

{% include phone.html file="app-widgets" caption="Widgets in different sizes" class="ys-phonefig" %}

Resizable widgets show a summary, the running experiments or the alerts of a server. Long-press the home screen, **Widgets**, **YSocial Monitor**; long-press a widget to configure it.

The last data received stay readable offline. Several servers can be saved, each with its own account.
