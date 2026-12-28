---
title: "Dashboard da terminale"
subtitle: "Quello che gira sul server, anche via SSH."
permalink: /it/monitor/
tabs: true
---

{% include shot.html file="term-overview" caption="Panoramica: esperimenti raggruppati per stato, con avanzamento, velocità e fine stimata (dati inventati, interfaccia in inglese)." %}

## Che cosa mostra

- Esperimenti per stato (in corso, in coda, completati, fermati, falliti) con avanzamento, velocità e tempo residuo
- Lo scheduler: capacità attiva e proiezioni per la coda
- Avvisi per simulazioni bloccate, lente, fallite o incoerenti e per disco quasi pieno
- CPU, RAM e dischi, con sonde opzionali per GPU, Ray, processi e Ollama
- Profili con nome, uno per database

## Comandi

| Comando | Che cosa fa |
|---|---|
| `ysocial-monitor` | Dashboard; campiona finché non esci, o segue il collector attivo |
| `ysocial-monitor collect` | Campiona senza interfaccia |
| `ysocial-monitor attach` | Mostra quello che il collector ha salvato |
| `ysocial-monitor snapshot --format json` | Stampa un campione per gli script (anche csv) |
| `ysocial-monitor check` | Verifica database e archivio |
| `ysocial-monitor profiles` | Elenca i profili |
| `ysocial-monitor serve` | Pubblica l'ultimo campione per l'app |

Aggiungi `--profile NOME` prima del comando per usare un profilo diverso da `default`. Su una macchina remota usa il tuo alias SSH:

```bash
ssh -t research-host 'ysocial-monitor --profile study attach'
```

## Tasti

| Tasto | Azione |
|---|---|
| **1 – 8** | Panoramica, in corso, in coda, storico, risorse, archivio, avvisi, log |
| **Enter / Esc** | Apre i dettagli / torna indietro |
| **Space, c, e** | Apre o chiude un gruppo, chiude tutti, apre tutti |
| **g / s** | Cambia raggruppamento / ordinamento |
| **/ · f** | Cerca · solo avvisi |
| **m / t** | Righe compatte / tema |
| **p / r** | Pausa / ricarica |
| **? / q** | Aiuto / esci |

{% include shot.html file="term-live" caption="La vista Live (tasto 2)." %}

## Leggere i numeri

- **Avanzamento**: round eseguiti su round attesi. Solo gli esperimenti completati mostrano 100%.
- **Tempo residuo**: servono almeno due campioni e 60 secondi; un riavvio o una lunga pausa lo azzerano.
- **↻** conta i riavvii visti dal collector mentre era attivo.
- Una simulazione ferma nei numeri è un segnale da controllare, non la prova di un guasto.

Il riferimento completo, con i campi esportati e le regole di stima, è in [docs/dashboard.md](https://github.com/YSocialTwin/ysocial_monitor/blob/main/docs/dashboard.md).
