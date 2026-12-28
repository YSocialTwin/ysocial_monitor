---
title: "Risoluzione problemi"
subtitle: "Dal sintomo al comando che lo spiega."
permalink: /it/troubleshooting/
tabs: false
---

{% include lab.html name="symptom" %}

## Controlli in ordine

1. **Versione**: `ysocial-monitor --version` sul server. Le funzioni nuove dell'app richiedono un monitor recente.
2. **Collector**: `ysocial-monitor --profile study snapshot --cached` deve mostrare un campione recente.
3. **API**: `systemctl status ysocial-monitor-api@study`, stesso account e profilo del collector.
4. **Rete**: VPN attiva, indirizzo e porta corretti, firewall aperto solo alla VPN.

> Quando chiedi aiuto non pubblicare profilo, database, log o indirizzi: riproduci il problema con dati inventati. [Issues](https://github.com/YSocialTwin/ysocial_monitor/issues)
{: .ys-tip}
