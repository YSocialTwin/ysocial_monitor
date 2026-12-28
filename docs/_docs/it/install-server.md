---
title: "Installare sul server"
subtitle: "Il monitor va sulla macchina che esegue YSocial."
permalink: /it/install-server/
tabs: false
goal: "Un collector che registra le simulazioni."
needs: "Una shell sulla macchina di YSocial."
time: "10 minuti"
---

## Requisiti

| | |
|---|---|
| Sistema | Linux, macOS o WSL |
| Python | 3.11 o successivo |
| Dati | accesso in lettura al database **SQLite** della dashboard di YSocial (no PostgreSQL) |
| Comandi di gestione | GNU Screen e `lsof` |

## Installa

Accedi con l'account che esegue YSocial, senza diritti di amministratore:

```bash
git clone https://github.com/YSocialTwin/ysocial_monitor.git
cd ysocial_monitor
bash install.sh
```

Apri un nuovo terminale. Ora hai `ysocial-monitor`, `ysocial-stats`, `ysocial-update` e i <a href='{{ site.baseurl }}/it/operations/'>comandi di gestione</a>. Con `bash install.sh --monitor-only` questi ultimi non vengono installati.

## Primo avvio

```bash
ysocial-monitor --profile study init --database /absolute/path/to/YSocial/y_web/db/dashboard.db
ysocial-monitor --profile study check
ysocial-monitor --profile study
```

`init` scrive `~/.config/ysocial-monitor/study.toml` e non sovrascrive mai un profilo esistente. Premi **q** per uscire dalla dashboard.

## Raccolta continua

L'app mostra ciò che il collector ha salvato, quindi tienilo attivo. Su Linux, come servizio utente:

```bash
mkdir -p ~/.config/systemd/user
cp examples/ysocial-monitor@.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ysocial-monitor@study.service
journalctl --user -u ysocial-monitor@study.service -n 40
sudo loginctl enable-linger "$USER"   # resta attivo dopo il logout
```

## Aggiorna

```bash
ysocial-update            # scarica e reinstalla tutto
ysocial-update --check    # elenca solo le novità
```

Poi riavvia il collector e il servizio dell'API, e controlla `ysocial-monitor --version`.

> Un utente amministratore distinto può avere gli stessi comandi: vedi la <a href='{{ site.baseurl }}/it/operations/'>pagina dei comandi</a>.
{: .ys-tip}
