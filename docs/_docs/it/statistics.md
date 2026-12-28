---
title: "Statistiche"
subtitle: "Grafici e confronti delle simulazioni, anche mentre girano."
permalink: /it/statistics/
tabs: true
---

Le statistiche vengono dal plugin **SimulationShelf** installato in YSocial: il monitor non calcola nulla di proprio e non modifica il plugin. È opzionale: senza, la voce semplicemente non compare.

## Che cosa vedi

| Sezione | Contenuto |
|---|---|
| Panoramica | dimensioni della simulazione, attività nel tempo, errori e uso degli LLM |
| Popolazione | chi sono gli agenti e come si comportano |
| Rete | crescita, coesione, componenti, distribuzioni di grado |
| Visibilità | cosa viene raccomandato e chi ottiene visibilità; modello nullo su richiesta |

<div class="ys-phones">
{% include phone.html file="app-stats" caption="Panoramica" %}
{% include phone.html file="app-population" caption="Popolazione" %}
{% include phone.html file="app-network" caption="Rete" %}
{% include phone.html file="app-matrix" caption="Visibilità" %}
{% include phone.html file="app-recommenders" caption="Raccomandatori" %}
</div>

## Copie e confronti

Gli esperimenti con la stessa configurazione (a parte seed, nome, porta e durata) sono **copie**: l'app li raccoglie in una scheda e può mostrarne la mediana con la fascia tra i quartili. **Confronta** mette fino a tre configurazioni sugli stessi assi ed elenca le impostazioni diverse.

<div class="ys-phones">
{% include phone.html file="app-copies" caption="Copie in una scheda" %}
{% include phone.html file="app-compare" caption="Confronto" %}
{% include phone.html file="app-queue" caption="Coda dei calcoli" %}
</div>

## Dal terminale

```bash
ysocial-stats --profile study check              # plugin e Python in uso
ysocial-stats --profile study compute 7          # calcola ciò che manca o è superato
ysocial-stats --profile study compute 7 --all    # tutte le copie dell'esperimento 7
ysocial-stats --profile study show 7 --all       # mediana e dispersione sulle copie
ysocial-stats --profile study export 7 --all     # CSV di ogni grafico, compressi
```

Perché l'app possa chiedere calcoli imposta `stats_compute = true`. Esegui questi comandi con l'account che fa girare YSocial e l'API, così tutti vedono gli stessi risultati.
