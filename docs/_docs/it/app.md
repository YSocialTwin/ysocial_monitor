---
title: "App Android"
subtitle: "Le stesse informazioni sul telefono, con notifiche e grafici."
permalink: /it/app/
tabs: true
---

## Follow

La home mostra conteggi, avvisi, controllo dell'interfaccia web, scheduler e avanzamento dei gruppi. Gli esperimenti si raggruppano, si filtrano per stato e piattaforma, si cercano e si **seguono** con una stella, che li porta in cima.

<div class="ys-phones">
{% include phone.html file="app-home" caption="Home" %}
{% include phone.html file="app-experiments" caption="Esperimenti" %}
{% include phone.html file="app-detail" caption="Una simulazione" %}
{% include phone.html file="app-resources" caption="Risorse" %}
{% include phone.html file="app-dark" caption="Tema scuro" %}
</div>

## Avvisi e notifiche

Gli avvisi si possono segnare come letti. Le notifiche di Android segnalano problemi, simulazioni terminate e statistiche pronte, circa ogni 15 minuti (più spesso mentre è in corso un calcolo richiesto da te); non sono notifiche push. Anche gli errori dell'app compaiono nella stessa pagina Avvisi.

<div class="ys-phones">
{% include phone.html file="app-alerts" caption="Avvisi" %}
{% include phone.html file="app-notifications" caption="Notifiche" %}
{% include phone.html file="app-errors" caption="Errori dai log" %}
{% include phone.html file="app-web" caption="Sbloccare l'interfaccia web" %}
</div>

## Capire

Con SimulationShelf ogni esperimento ha statistiche, confronti tra configurazioni e mediane sulle copie; grafici e dati si possono condividere. <a href="{{ site.baseurl }}/it/statistics/">Statistiche</a>

<div class="ys-phones">
{% include phone.html file="app-stats" caption="Panoramica" %}
{% include phone.html file="app-network" caption="Rete" %}
{% include phone.html file="app-compare" caption="Confronto" %}
{% include phone.html file="app-share" caption="Condivisione" %}
</div>

## Controllare la configurazione

**Parametri e file** mostra com'è stato configurato un esperimento: una pagina per il server e una per ogni client, per argomento, con ricerca. Password, chiavi, indirizzi e percorsi vengono rimossi sul server.

<div class="ys-phones">
{% include phone.html file="app-config" caption="Parametri" %}
{% include phone.html file="app-config-actions" caption="Ritmo giornaliero e azioni" %}
</div>

## Sulla schermata home

{% include phone.html file="app-widgets" caption="Widget di varie dimensioni" class="ys-phonefig" %}

I widget ridimensionabili mostrano un riepilogo, gli esperimenti in corso o gli avvisi di un server. Tieni premuta la home, **Widget**, **YSocial Monitor**; tieni premuto un widget per configurarlo.

Gli ultimi dati ricevuti restano leggibili offline. Si possono salvare più server, ciascuno con il proprio account.
