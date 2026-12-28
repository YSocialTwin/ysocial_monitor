---
title: "Configurazione"
subtitle: "Un profilo per database; valori predefiniti sensati."
permalink: /it/configuration/
tabs: false
---

Ogni profilo è un file TOML, `~/.config/ysocial-monitor/<nome>.toml`, scritto da `init` con tutte le opzioni. **Cambia la riga esistente** (una chiave ripetuta rende il file non valido), usa percorsi assoluti o `~/…`, poi riavvia collector, dashboard e API.

{% include lab.html name="options" %}

## Dove stanno le cose

| | Posizione |
|---|---|
| Profilo | `~/.config/ysocial-monitor/<profile>.toml` |
| Storico e stato | `~/.local/state/ysocial-monitor/<profile>/` |

## Funzioni opzionali dell'app

Sono tutte spente in partenza.

- **`show_config`**: parametri e file. Segreti, indirizzi e percorsi sono filtrati, ma un filtro non riconosce ogni frase sensibile in un prompt.
- **`log_errors`**: errori dai log, che possono citare testi trattati dalla simulazione.
- **`stats_compute`**: calcolo delle statistiche su richiesta, uno alla volta e a bassa priorità.
- **`frontend_control`**: attivare e disattivare dall’app l’interfaccia web degli esperimenti. Scrive lo stato dell’esperimento nel database della dashboard.
- **`web_restart`**: vedi sotto.

## Sbloccare l'interfaccia web

Se non è avviato con `YSOCIAL_THREADED=1`, YSocial su Linux serve una richiesta alla volta: una connessione lasciata a metà da una VPN caduta può fermare tutta l'interfaccia. Con `web_url` e `web_restart = true`, un amministratore può chiudere le connessioni appese o riavviare il processo web dall'app (Linux con systemd):

```bash
ysocial-monitor --profile study web-restart --units ~/ysocial-web-units
# leggi i file, poi esegui le due righe sudo stampate dal comando
```

Poi riavvia il servizio dell'API. Le simulazioni continuano; `web_url` deve puntare al processo web stesso, non a un proxy.
