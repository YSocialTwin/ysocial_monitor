---
title: "Installare l'app"
subtitle: "Dall'artefatto di compilazione alla prima schermata."
permalink: /it/install-app/
tabs: false
goal: "L'app sul telefono."
needs: "Android 8+ e un account GitHub."
time: "5 minuti"
---

## Scarica l'APK

{% include phone.html file="app-servers" caption="Primo avvio" class="ys-phonefig" %}

1. Apri le [esecuzioni del workflow](https://github.com/YSocialTwin/ysocial_monitor_app/actions) (serve l'accesso a GitHub).
2. Scegli l'ultima riuscita e scarica l'artefatto `ysocial-monitor-apk`: è uno zip.
3. Scompattalo e apri l'APK sul telefono, consentendo l'installazione da quella fonte. Preferisci `app-release.apk` se c'è.

Servono Android 8 o successivo e `ysocial_monitor` 4.5 o successivo sul server (consigliato l'ultimo).

## Aggiungi il server

**Aggiungi server**: un nome, l'indirizzo VPN, la porta (8765), poi e-mail e password, oppure un token.

<div class="ys-phones">
{% include phone.html file="app-signin" caption="Accesso" %}
{% include phone.html file="app-certificate" caption="Accettare il certificato" %}
{% include phone.html file="app-home" caption="Fatto" %}
</div>

## Aprire YSocial dall'app

Il pulsante **↗** apre l'interfaccia web nel browser. Il telefono deve poterla raggiungere: YSocial ascolta su `localhost`, quindi avvialo con `--host` impostato sull'indirizzo VPN, o pubblicalo con un proxy. Si può indicare un indirizzo diverso per ogni server.

## Aggiornare e compilare

Un APK di debug ha una firma nuova a ogni compilazione: disinstalla prima il vecchio (i server salvati si perdono). Le versioni release firmate con la tua chiave si aggiornano sopra; vedi il [README](https://github.com/YSocialTwin/ysocial_monitor_app#signing).

```bash
git clone https://github.com/YSocialTwin/ysocial_monitor_app.git
cd ysocial_monitor_app
./gradlew assembleDebug      # JDK 17, Android SDK 35
```
