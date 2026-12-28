---
title: "Statistics"
subtitle: "Charts and comparisons of your runs, also while they go on."
permalink: /statistics/
tabs: true
---

Statistics come from the **SimulationShelf** plugin installed in YSocial: the monitor computes nothing of its own and does not change the plugin. It is optional: without it the entry is simply not shown.

## What you see

| Section | Content |
|---|---|
| Overview | size of the run, activity over time, errors and LLM usage |
| Population | who the agents are and how they behave |
| Network | growth, cohesion, components, degree distributions |
| Visibility | what is recommended and who gets seen; null model on request |

<div class="ys-phones">
{% include phone.html file="app-stats" caption="Overview" %}
{% include phone.html file="app-population" caption="Population" %}
{% include phone.html file="app-network" caption="Network" %}
{% include phone.html file="app-matrix" caption="Visibility" %}
{% include phone.html file="app-recommenders" caption="Recommenders" %}
</div>

## Copies and comparisons

Experiments with the same configuration (seed, name, port and duration aside) are **copies**: the app folds them in one card and can show their median with the band between the quartiles. **Compare** puts up to three configurations on the same axes and lists the settings that differ.

<div class="ys-phones">
{% include phone.html file="app-copies" caption="Copies in one card" %}
{% include phone.html file="app-compare" caption="Comparison" %}
{% include phone.html file="app-queue" caption="Computation queue" %}
</div>

## From the terminal

```bash
ysocial-stats --profile study check              # plugin and Python in use
ysocial-stats --profile study compute 7          # compute what is missing or outdated
ysocial-stats --profile study compute 7 --all    # every copy of experiment 7
ysocial-stats --profile study show 7 --all       # median and spread over the copies
ysocial-stats --profile study export 7 --all     # CSV of every chart, zipped
```

To let the app ask for computations set `stats_compute = true`. Run these commands as the account that runs YSocial and the API, so that all see the same results.
