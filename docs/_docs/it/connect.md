---
title: "Collegare il telefono"
subtitle: "Pubblica il monitor per i tuoi dispositivi, in sicurezza."
permalink: /it/connect/
tabs: false
goal: "L'app collegata al tuo server."
needs: "Il monitor installato e una VPN."
time: "10 minuti"
---

Il telefono parla con `ysocial-monitor serve`, che ascolta su **un solo** indirizzo del server. La via consigliata è una VPN (WireGuard, Tailscale, quella del tuo ente): non esporre mai la porta a Internet.

{% include lab.html name="connect" %}

## Quale accesso

| | Account YSocial | Token |
|---|---|---|
| HTTPS | obbligatorio | consigliato; HTTP semplice solo in una VPN fidata |
| Cosa vede | ciò che quell'account vede in YSocial (admin, ricercatore) | tutto, oppure un account con `--user` |
| Revoca | cambia la password, o attendi la scadenza | `token revoke NAME` |

## Il certificato

{% include phone.html file="app-certificate" caption="Primo collegamento: confronta e accetta" class="ys-phonefig" %}

`ysocial-monitor cert` crea un certificato autofirmato. `serve` ne stampa l'impronta SHA-256: al primo collegamento l'app mostra quella che riceve. **Confrontale**, poi tocca Accetta: da allora solo quel certificato è valido.

## Come servizio permanente

Copia il modello, imposta `User=` e il percorso in `ExecStart=` sul tuo account, poi abilitalo:

```bash
sudo cp examples/ysocial-monitor-api@.service /etc/systemd/system/
sudo nano /etc/systemd/system/ysocial-monitor-api@.service
sudo systemctl daemon-reload
sudo systemctl enable --now ysocial-monitor-api@study
```

Gli endpoint sono documentati nella [API guide](https://github.com/YSocialTwin/ysocial_monitor/blob/main/docs/api.md).
