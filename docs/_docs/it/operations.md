---
title: "Comandi di gestione"
subtitle: "Avviare, fermare, riavviare e archiviare YSocial su Linux e macOS."
permalink: /it/operations/
tabs: false
---

> **A differenza del monitor, questi comandi possono fermare i job e spostare o cancellare dati.** Provali prima con esperimenti sacrificabili.
{: .ys-note}

| Comando | Che cosa fa |
|---|---|
| `ysocial / ysocial-start` | Avvia YSocial in una sessione Screen |
| `ysocial-status` | Scheduler, job, porta e processi Ray; non modifica nulla |
| `ysocial-stop` | Salva il database, poi ferma (chiede di scrivere STOP) |
| `ysocial-restart` | Ferma, poi riavvia solo se l'arresto è riuscito |
| `ysocial-storage` | Anteprima di ciò che si può archiviare |
| `ysocial-archive [ID] --apply` | Sposta gli esperimenti completati in archivio |
| `ysocial-verify [ID]` | Controllo di integrità di un esperimento archiviato |
| `ysocial-cleanup [ID] --apply` | **Elimina** gli originali conservati dopo il periodo di attesa |
| `ysocial-restore ID --apply` | Riporta un esperimento in locale |
| `ysocial-update` | Aggiorna monitor e comandi |

Senza `--apply`, archiviazione, pulizia e ripristino non spostano né cancellano nulla.

## Preparazione

```bash
nano ~/.config/ysocial-ops/control.toml   # checkout, launcher, host, port
ysocial-start --check                     # quale Python verrebbe usato
ysocial-start
ysocial-status
ysocial-stop --dry-run
```

## Da un utente amministratore

Se YSocial gira con un account dedicato, puoi dare al tuo utente amministratore gli stessi nomi, eseguiti via `sudo` come quell'account. Copia `ops/aliases.bash` in `~/.config/ysocial-ops/` e aggiungi a `~/.bashrc`:

```bash
YSOCIAL_ACCOUNT=appuser
source ~/.config/ysocial-ops/aliases.bash
```

Launcher, dischi d'archivio, timer e differenze tra sistemi sono nella [guida operativa](https://github.com/YSocialTwin/ysocial_monitor/blob/main/ops/README.md).
