---
title: "Sicurezza e privacy"
subtitle: "Cosa viene letto, cosa esce dal server, cosa resta sul telefono."
permalink: /it/security/
tabs: false
---

## Sul server

- Il database della dashboard è aperto **in sola lettura**; le osservazioni sono salvate a parte, in file privati.
- Nessuna porta è aperta se non avvii `serve`, che rifiuta di ascoltare su tutte le interfacce.
- I token sono salvati come hash SHA-256; le password sono verificate con YSocial e mai salvate. I tentativi ripetuti vengono bloccati.
- Le risposte contengono nomi di esperimenti, gruppi, client e modelli, ma niente percorsi, PID o log (log e configurazione solo se li abiliti, filtrati).

## Sul telefono

- I token sono cifrati con una chiave dell'Android Keystore ed esclusi dai backup.
- Dati in cache, widget e notifiche mostrano i nomi degli esperimenti, eventualmente sulla schermata di blocco.
- Telefono perso: `ysocial-monitor token list` e `token revoke`, oppure cambia la password YSocial.

## Buone pratiche

- Usa una VPN e HTTPS; non pubblicare mai la porta su Internet.
- Esegui tutto con un account dedicato e senza privilegi.

Dettagli: [monitor](https://github.com/YSocialTwin/ysocial_monitor/blob/main/SECURITY.md) · [app](https://github.com/YSocialTwin/ysocial_monitor_app/blob/main/SECURITY.md).
