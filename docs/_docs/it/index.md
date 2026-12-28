---
title: "YSocial Monitor"
subtitle: "Segui le simulazioni di YSocial dal terminale e dal telefono, senza toccarle."
permalink: /it/
tabs: false
---

<div class="ys-hero2">
  <div class="t"><img src="{{ site.baseurl }}/assets/images/screens/term-overview-s.webp" alt="Dashboard da terminale con esperimenti in corso, in coda e completati"></div>
  <div class="p"><img src="{{ site.baseurl }}/assets/images/screens/app-home-s.webp" alt="Home dell'app con conteggi e avvisi"></div>
</div>
<div class="ys-buttons"><a class="main" href="{{ site.baseurl }}/it/install-server/">Installa sul server</a><a href="{{ site.baseurl }}/it/connect/">Collega il telefono</a><a href="{{ site.baseurl }}/it/app/">Guarda l'app</a></div>

Una simulazione di [YSocial](https://y-not.social) può durare giorni. **YSocial Monitor** risponde, in ogni momento e da ovunque,
alle domande a cui altrimenti risponderesti aprendo i log: *sta ancora avanzando? quando finirà? si è rotto qualcosa? la macchina è
piena?* È composto da due parti:

- **[ysocial_monitor](https://github.com/YSocialTwin/ysocial_monitor)** gira sulla macchina di YSocial: un collector, una dashboard da terminale e, se vuoi, una piccola API.
- **[ysocial_monitor_app](https://github.com/YSocialTwin/ysocial_monitor_app)** è l'app Android che legge quell'API.

{% include lab.html name="flow" %}

## Che cosa ottieni

<div class="ys-grid">
  <div class="ys-card"><h3>A colpo d'occhio</h3><p>Esperimenti per stato, avanzamento, velocità e fine stimata; scheduler e coda. <a href="{{ site.baseurl }}/it/monitor/">Dashboard</a></p></div>
  <div class="ys-card"><h3>Avvisato in tempo</h3><p>Simulazioni bloccate, lente, fallite o che si riavviano, disco pieno, interfaccia web ferma. <a href="{{ site.baseurl }}/it/app/">Notifiche</a></p></div>
  <div class="ys-card"><h3>Risultati mentre gira</h3><p>Grafici di rete, popolazione e visibilità, confronti e copie, con il plugin SimulationShelf. <a href="{{ site.baseurl }}/it/statistics/">Statistiche</a></p></div>
  <div class="ys-card"><h3>Com'è configurata</h3><p>Parametri di server e client, ordinati per argomento, senza segreti. <a href="{{ site.baseurl }}/it/app/">App</a></p></div>
  <div class="ys-card"><h3>Sicuro per costruzione</h3><p>Il database sorgente è in sola lettura; l'app non avvia né ferma simulazioni. <a href="{{ site.baseurl }}/it/security/">Sicurezza</a></p></div>
  <div class="ys-card"><h3>Italiano e inglese</h3><p>Dashboard, app e questo sito, con tema chiaro e scuro. <a href="{{ site.baseurl }}/it/configuration/">Configurazione</a></p></div>
</div>

## Da dove cominciare

<ol class="ys-steps">
  <li><h3>Installa il monitor</h3><p>Uno script sulla macchina che esegue YSocial.</p><small><a href="{{ site.baseurl }}/it/install-server/">10 min</a></small></li>
  <li><h3>Pubblicalo sulla VPN</h3><p>Certificato o token, poi un comando.</p><small><a href="{{ site.baseurl }}/it/connect/">10 min</a></small></li>
  <li><h3>Installa l'app</h3><p>Un APK dall'ultima compilazione.</p><small><a href="{{ site.baseurl }}/it/install-app/">5 min</a></small></li>
  <li><h3>Regolalo</h3><p>Soglie e funzioni opzionali.</p><small><a href="{{ site.baseurl }}/it/configuration/">quando serve</a></small></li>
</ol>

> **Osserva, non guida.** Le sole cose che l'app può chiedere al server, ciascuna spenta finché non la abiliti, sono il calcolo
> delle statistiche e lo sblocco dell'interfaccia web di YSocial.
{: .ys-note}
