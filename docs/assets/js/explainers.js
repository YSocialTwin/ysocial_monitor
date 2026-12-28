/* Interactive boxes of the YSocial Monitor documentation. Vanilla JavaScript, no dependencies, nothing is sent anywhere.
   Usage: <div class="ys-lab" data-lab="connect"></div>. The language is the one of <html lang>. */
(function () {
  'use strict';
  var doc = document;
  var IT = (doc.documentElement.getAttribute('lang') || 'en') === 'it';

  /* ---------- tiny helpers ---------- */
  function h(tag, attrs, kids) {
    var e = doc.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'class') e.className = attrs[k];
      else if (k === 'text') e.textContent = attrs[k];
      else e.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c != null) e.appendChild(typeof c === 'string' ? doc.createTextNode(c) : c); });
    return e;
  }
  function t(en, it) { return IT ? it : en; }
  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }
  function pyRound(x) { var f = Math.floor(x), d = x - f; if (d > 0.5) return f + 1; if (d < 0.5) return f; return f % 2 === 0 ? f : f + 1; }
  function halfUp(x) { return Math.floor(x + 0.5); }
  function pct(x) { return Math.round(x * 1000) / 10 + '%'; }
  function num(x) { return String(Math.round(x * 100) / 100); }
  function rng(seed) { var a = seed >>> 0; return function () { a += 0x6D2B79F5; var r = Math.imul(a ^ a >>> 15, 1 | a); r ^= r + Math.imul(r ^ r >>> 7, 61 | r); return ((r ^ r >>> 14) >>> 0) / 4294967296; }; }
  function normal(r) { var u = 0, v = 0; while (u === 0) u = r(); while (v === 0) v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }

  function slider(label, min, max, step, val, fmt, on) {
    var out = h('output', { text: fmt ? fmt(val) : String(val) });
    var inp = h('input', { type: 'range', min: min, max: max, step: step, value: val });
    inp.addEventListener('input', function () { var v = parseFloat(inp.value); out.textContent = fmt ? fmt(v) : String(v); on(v); });
    var el = h('label', {}, [h('b', {}, [h('span', { text: label }), out]), inp]);
    el.set = function (v) { inp.value = v; out.textContent = fmt ? fmt(v) : String(v); };
    return el;
  }
  function select(label, options, val, on) {
    var s = h('select');
    options.forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (o[0] === val) op.selected = true; s.appendChild(op); });
    s.addEventListener('change', function () { on(s.value); });
    return h('label', {}, [h('b', {}, [h('span', { text: label })]), s]);
  }
  function seg(label, options, val, on) {
    var box = h('div', { class: 'ys-seg', role: 'group', 'aria-label': label }), btns = [];
    options.forEach(function (o) {
      var b = h('button', { type: 'button', text: o[1], 'aria-pressed': o[0] === val ? 'true' : 'false' });
      b.addEventListener('click', function () { btns.forEach(function (x) { x.setAttribute('aria-pressed', 'false'); }); b.setAttribute('aria-pressed', 'true'); on(o[0]); });
      btns.push(b); box.appendChild(b);
    });
    return h('label', {}, [h('b', {}, [h('span', { text: label })]), box]);
  }
  function check(label, val, on) {
    var c = h('input', { type: 'checkbox' }); c.checked = !!val;
    c.addEventListener('change', function () { on(c.checked); });
    return h('label', { class: 'ys-chk' }, [c, h('span', { text: label })]);
  }
  function kpi(label, value, cls) { return h('div', { class: 'ys-kpi' + (cls ? ' ' + cls : '') }, [h('small', { text: label }), h('b', { text: String(value) })]); }
  function msg(text, cls) { return h('div', { class: 'ys-msg' + (cls ? ' is-' + cls : ''), text: text }); }
  function bars(rows, max) {
    var m = max || Math.max.apply(null, rows.map(function (r) { return r[1]; }).concat([1e-9]));
    return h('div', { class: 'ys-bars' }, rows.map(function (r) {
      var i = h('i'); i.style.width = clamp(r[1] / m * 100, 0, 100) + '%';
      return h('div', { class: 'ys-bar' }, [h('span', { text: r[0] }), h('div', {}, [i]), h('em', { text: r[2] != null ? r[2] : num(r[1]) })]);
    }));
  }
  function table(head, rows) {
    return h('table', { class: 'ys-table-mini' }, [
      h('thead', {}, [h('tr', {}, head.map(function (x) { return h('th', { text: x }); }))]),
      h('tbody', {}, rows.map(function (r) { return h('tr', {}, r.map(function (x) { return h('td', { text: String(x) }); })); }))
    ]);
  }
  function svg(w, hgt) { var s = doc.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('viewBox', '0 0 ' + w + ' ' + hgt); s.setAttribute('class', 'ys-plot'); s.setAttribute('role', 'img'); return s; }
  function sv(s, tag, attrs, text) { var e = doc.createElementNS('http://www.w3.org/2000/svg', tag); Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); }); if (text != null) e.textContent = text; s.appendChild(e); return e; }
  function shell(host, title, controls, out) {
    host.textContent = '';
    host.appendChild(h('div', { class: 'ys-lab-head' }, [h('p', { class: 'ys-lab-title', text: title }), h('span', { class: 'ys-lab-hint', text: t('Everything stays in your browser.', 'Tutto resta nel tuo browser.') })]));
    host.appendChild(h('div', { class: 'ys-lab-body' }, [h('div', { class: 'ys-ctl' }, controls), out]));
  }

  var LABS = {};

  /* ---------- home: how the pieces talk ---------- */
  LABS.flow = function (host) {
    var parts = [
      ['YSocial', t('simulations + database', 'simulazioni + database'), t('YSocial runs the experiments and keeps its dashboard database. The monitor opens that database read-only and never migrates it.', 'YSocial esegue gli esperimenti e tiene il database della dashboard. Il monitor lo apre in sola lettura e non lo migra mai.')],
      [t('Collector', 'Collector'), 'ysocial-monitor collect', t('Every 30 seconds (configurable) it samples state, progress, machine resources and alerts, and stores them in its own private history.', 'Ogni 30 secondi (configurabile) campiona stato, avanzamento, risorse della macchina e avvisi, e li salva nel proprio storico privato.')],
      [t('Terminal', 'Terminale'), 'ysocial-monitor', t('The dashboard reads that history: eight views, also over SSH. No network port is involved.', 'La dashboard legge quello storico: otto viste, anche via SSH. Nessuna porta di rete è coinvolta.')],
      ['API', 'ysocial-monitor serve', t('Optional. Publishes the last sample on one address of the machine, normally the VPN one, to devices with a token or a YSocial account.', 'Opzionale. Pubblica l’ultimo campione su un solo indirizzo della macchina, di norma quello della VPN, ai dispositivi con token o account YSocial.')],
      ['App', 'Android', t('Shows experiments, resources, alerts, statistics and configuration; sends notifications and keeps the last data for offline reading.', 'Mostra esperimenti, risorse, avvisi, statistiche e configurazione; invia notifiche e conserva gli ultimi dati per leggerli offline.')]
    ];
    var body = h('div', { class: 'ys-msg' }), row = h('div', { class: 'ys-flow' }), btns = [];
    function pick(i) { btns.forEach(function (b, k) { b.setAttribute('aria-pressed', k === i ? 'true' : 'false'); }); body.textContent = parts[i][2]; }
    parts.forEach(function (p, i) {
      if (i) row.appendChild(h('span', { class: 'arr', 'aria-hidden': 'true', text: '→' }));
      var b = h('button', { type: 'button' }, [h('b', { text: p[0] }), h('small', { text: p[1] })]);
      b.addEventListener('click', function () { pick(i); }); btns.push(b); row.appendChild(b);
    });
    host.textContent = '';
    host.appendChild(h('div', { class: 'ys-lab-head' }, [h('p', { class: 'ys-lab-title', text: t('From the simulation to your pocket', 'Dalla simulazione alla tasca') }), h('span', { class: 'ys-lab-hint', text: t('Click a block.', 'Clicca un blocco.') })]));
    host.appendChild(row); host.appendChild(h('p', {})); host.appendChild(body); pick(0);
  };

  function code(text) {
    var pre = h('pre', { class: 'ys-code', text: text }), b = h('button', { type: 'button', class: 'ys-copy2', text: t('Copy', 'Copia') });
    b.addEventListener('click', function () { if (navigator.clipboard) navigator.clipboard.writeText(text).then(function () { b.textContent = t('Copied', 'Copiato'); setTimeout(function () { b.textContent = t('Copy', 'Copia'); }, 1500); }); });
    return h('div', { style: 'position:relative' }, [pre, b]);
  }
  function textBox(label, val, on) {
    var i = h('input', { type: 'text', value: val, autocomplete: 'off', spellcheck: 'false' });
    i.addEventListener('input', function () { on(i.value.trim()); });
    return h('label', {}, [h('b', {}, [h('span', { text: label })]), i]);
  }
  function safe(v, fallback) { v = String(v || '').replace(/[^A-Za-z0-9_.@:+-]/g, ''); return v || fallback; }

  /* ---------- connect: commands for your setup ---------- */
  LABS.connect = function (host) {
    var S = { profile: 'study', addr: '10.0.0.1', port: '8765', how: 'password', email: 'you@example.org', stats: false, fw: false };
    var out = h('div', { class: 'ys-out' });
    function draw() {
      out.textContent = '';
      var p = safe(S.profile, 'study'), a = safe(S.addr, '10.0.0.1'), port = safe(S.port, '8765'), n = 0;
      function step(title, text) { out.appendChild(h('b', { text: (++n) + '. ' + title })); out.appendChild(code(text)); }
      var toml = ['api_host = "' + a + '"', 'api_port = ' + (parseInt(port, 10) || 8765)];
      if (S.how === 'password') { step(t('Create the certificate', 'Crea il certificato'), 'ysocial-monitor --profile ' + p + ' cert'); toml.push('api_tls_cert = "~/.config/ysocial-monitor/api.pem"', 'api_tls_key = "~/.config/ysocial-monitor/api.key"', 'api_login = true'); }
      if (S.stats) toml.push('stats_compute = true');
      step(t('Change these lines, already present in', 'Cambia queste righe, già presenti in') + ' ~/.config/ysocial-monitor/' + p + '.toml', toml.join('\n'));
      if (S.how === 'token') step(t('Create a token (printed once)', 'Crea un token (mostrato una volta sola)'), 'ysocial-monitor --profile ' + p + ' token add phone --user ' + safe(S.email, 'you@example.org'));
      if (S.fw) step(t('Open the port to the VPN only (Ubuntu firewall)', 'Apri la porta solo alla VPN (firewall di Ubuntu)'), 'sudo ufw allow from VPN_SUBNET to ' + a + ' port ' + port + ' proto tcp');
      step(t('Keep the collector running, then publish', 'Tieni attivo il collector, poi pubblica'), 'ysocial-monitor --profile ' + p + ' collect   # ' + t('its own terminal or service', 'in un terminale o servizio a sé') + '\nysocial-monitor --profile ' + p + ' serve');
      out.appendChild(h('div', { class: 'ys-msg is-ok' }, [h('span', { text: t('In the app: Add server → address ', 'Nell’app: Aggiungi server → indirizzo ') + a + t(', port ', ', porta ') + port + (S.how === 'password' ? t(', your YSocial e-mail and password; confirm the certificate.', ', e-mail e password YSocial; conferma il certificato.') : t(', the token.', ', il token.')) })]));
    }
    var fwBox = check(t('The server has a firewall (ufw)', 'Il server ha un firewall (ufw)'), S.fw, function (v) { S.fw = v; draw(); });
    shell(host, t('Build your setup', 'Componi la tua configurazione'), [
      textBox(t('Monitor profile', 'Profilo del monitor'), S.profile, function (v) { S.profile = v; draw(); }),
      textBox(t('VPN address of the server', 'Indirizzo VPN del server'), S.addr, function (v) { S.addr = v; draw(); }),
      textBox(t('Port', 'Porta'), S.port, function (v) { S.port = v; draw(); }),
      select(t('How the phone signs in', 'Come accede il telefono'), [['password', t('YSocial account (HTTPS)', 'Account YSocial (HTTPS)')], ['token', t('Token made on the server', 'Token creato sul server')]], S.how, function (v) { S.how = v; draw(); }),
      textBox(t('Account the token is limited to', 'Account a cui è limitato il token'), S.email, function (v) { S.email = v; draw(); }),
      check(t('Let the app ask for statistics', 'Permetti all’app di chiedere le statistiche'), S.stats, function (v) { S.stats = v; draw(); }),
      fwBox
    ], out);
    draw();
  };

  /* ---------- configuration: option explorer ---------- */
  var OPTS = [
    ['general', 'language', '"it"', 'Interface language: "en" or "it".', 'Lingua dell’interfaccia: "en" o "it".'],
    ['general', 'database', '"/path/to/dashboard.db"', 'The YSocial dashboard database, set by init.', 'Il database della dashboard YSocial, impostato da init.'],
    ['general', 'experiments', '""', 'Experiments folder; empty: next to the db directory.', 'Cartella degli esperimenti; vuota: accanto alla cartella db.'],
    ['general', 'interval', '30', 'Seconds between samples (10–300).', 'Secondi tra due campioni (10–300).'],
    ['general', 'retention_days', '14', 'Days of metric history.', 'Giorni di storico delle metriche.'],
    ['general', 'theme', '"textual-dark"', 'Theme of the terminal dashboard.', 'Tema della dashboard da terminale.'],
    ['alerts', 'stall_minutes', '15', 'Minutes without progress before a run is reported as stalled.', 'Minuti senza avanzamento prima di segnalare un blocco.'],
    ['alerts', 'slow_fraction', '0.4', 'Threshold (between 0 and 1) for slow runs.', 'Soglia (tra 0 e 1) per le simulazioni lente.'],
    ['alerts', 'disk_warning_gib', '10', 'Low disk space alert, in GiB.', 'Avviso di spazio su disco, in GiB.'],
    ['alerts', 'restart_alert', '3', 'Alert after this many restarts of a run within an hour.', 'Avvisa dopo questo numero di riavvii in un’ora.'],
    ['alerts', 'web_url', '"http://127.0.0.1:8080/"', 'Check that the YSocial web page answers.', 'Controlla che la pagina web di YSocial risponda.'],
    ['alerts', 'web_timeout', '10', 'Seconds allowed to that check.', 'Secondi concessi a quel controllo.'],
    ['app', 'api_host', '"10.0.0.1"', 'The one address the API listens on, normally the VPN one.', 'L’unico indirizzo su cui ascolta l’API, di norma quello della VPN.'],
    ['app', 'api_port', '8765', 'Port of the API.', 'Porta dell’API.'],
    ['app', 'api_tls_cert', '"~/.config/ysocial-monitor/api.pem"', 'Certificate for HTTPS.', 'Certificato per HTTPS.'],
    ['app', 'api_tls_key', '"~/.config/ysocial-monitor/api.key"', 'Its private key.', 'La sua chiave privata.'],
    ['app', 'api_login', 'true', 'Sign in with YSocial accounts (needs HTTPS).', 'Accesso con account YSocial (richiede HTTPS).'],
    ['app', 'api_token_days', '90', 'How long a sign-in lasts.', 'Durata di un accesso.'],
    ['features', 'stats_compute', 'true', 'The app may ask the server to compute statistics.', 'L’app può chiedere al server di calcolare le statistiche.'],
    ['features', 'stats_plugin', '""', 'SimulationShelf folder, if not in external/ of YSocial.', 'Cartella di SimulationShelf, se non è in external/ di YSocial.'],
    ['features', 'stats_python', '""', 'Python that runs the plugin, if not the one of YSocial.', 'Python che esegue il plugin, se non è quello di YSocial.'],
    ['features', 'show_config', 'true', 'Parameters and configuration files in the app, filtered.', 'Parametri e file di configurazione nell’app, filtrati.'],
    ['features', 'log_errors', 'true', 'Recent errors from the experiment logs in the app, filtered.', 'Errori recenti dai log degli esperimenti nell’app, filtrati.'],
    ['features', 'web_restart', 'true', 'Administrators may unblock or restart the web interface from the app.', 'Gli amministratori possono sbloccare o riavviare l’interfaccia web dall’app.'],
    ['probes', 'gpu', 'true', 'Read NVIDIA GPU metrics.', 'Legge le metriche della GPU NVIDIA.'],
    ['probes', 'ray', 'true', 'Estimate Ray workers.', 'Stima i worker Ray.'],
    ['probes', 'ray_dir', '""', 'Ray directory to look at.', 'Cartella di Ray da osservare.'],
    ['probes', 'processes', 'false', 'List processes.', 'Elenca i processi.'],
    ['probes', 'scheduler_logs', 'false', 'Show recent scheduler messages.', 'Mostra i messaggi recenti dello scheduler.'],
    ['probes', 'ollama_url', '"http://127.0.0.1:11434"', 'Show the models Ollama has loaded.', 'Mostra i modelli caricati da Ollama.'],
    ['storage', 'storage_minutes', '10', 'How often experiment sizes are measured.', 'Ogni quanto si misurano le dimensioni degli esperimenti.'],
    ['storage', 'archive_root', '""', 'Archive folder to watch (read-only).', 'Cartella d’archivio da osservare (sola lettura).'],
    ['storage', 'archive_mount', '""', 'Mount point that must hold the archive.', 'Punto di mount che deve contenere l’archivio.'],
    ['storage', 'archive_uuid', '""', 'Expected filesystem UUID (Linux).', 'UUID del filesystem atteso (Linux).'],
    ['storage', 'retired_root', '""', 'Folder with the receipts of retired originals.', 'Cartella con le ricevute degli originali ritirati.'],
    ['storage', 'archive_service', '""', 'System unit of the archiver, to report its state.', 'Unità di sistema dell’archiviazione, per riportarne lo stato.'],
    ['storage', 'archive_timer', '""', 'Its timer unit.', 'La sua unità timer.'],
    ['storage', 'archive_minutes', '30', 'Minutes used for the archive checks.', 'Minuti usati per i controlli d’archivio.']
  ];
  LABS.options = function (host) {
    var groups = [['all', t('All', 'Tutte')], ['general', t('General', 'Generali')], ['alerts', t('Alerts', 'Avvisi')], ['app', t('App access', 'Accesso app')], ['features', t('App features', 'Funzioni app')], ['probes', t('Probes', 'Sonde')], ['storage', t('Storage', 'Archivio')]];
    var group = 'all', q = '', picked = {}, list = h('div', { class: 'ys-optlist' }), out = h('div');
    function drawOut() {
      out.textContent = '';
      var lines = OPTS.filter(function (o) { return picked[o[1]]; }).map(function (o) { return o[1] + ' = ' + o[2]; });
      if (lines.length) out.appendChild(code(lines.join('\n')));
      else out.appendChild(h('div', { class: 'ys-msg', text: t('Tick the options you want to change: their lines appear here.', 'Spunta le opzioni da cambiare: qui compaiono le righe.') }));
    }
    function draw() {
      list.textContent = '';
      OPTS.forEach(function (o) {
        var help = IT ? o[4] : o[3];
        if (group !== 'all' && o[0] !== group) return;
        if (q && (o[1] + ' ' + help).toLowerCase().indexOf(q) < 0) return;
        var c = h('input', { type: 'checkbox' }); c.checked = !!picked[o[1]];
        c.addEventListener('change', function () { picked[o[1]] = c.checked; drawOut(); });
        list.appendChild(h('label', { class: 'ys-opt' }, [c, h('div', {}, [h('code', { text: o[1] }), h('p', { text: help })])]));
      });
      if (!list.childNodes.length) list.appendChild(h('p', { text: t('No option matches.', 'Nessuna opzione corrisponde.') }));
    }
    var search = h('input', { type: 'search', placeholder: t('Search an option…', 'Cerca un’opzione…'), 'aria-label': t('Search an option', 'Cerca un’opzione') });
    search.addEventListener('input', function () { q = search.value.trim().toLowerCase(); draw(); });
    var sg = h('div', { class: 'ys-seg' });
    groups.forEach(function (g) {
      var b = h('button', { type: 'button', text: g[1], 'aria-pressed': g[0] === 'all' ? 'true' : 'false' });
      b.addEventListener('click', function () { group = g[0]; Array.prototype.forEach.call(sg.children, function (x) { x.setAttribute('aria-pressed', 'false'); }); b.setAttribute('aria-pressed', 'true'); draw(); });
      sg.appendChild(b);
    });
    host.textContent = '';
    host.appendChild(h('div', { class: 'ys-lab-head' }, [h('p', { class: 'ys-lab-title', text: t('Profile options', 'Opzioni del profilo') }), h('span', { class: 'ys-lab-hint', text: t('The values shown are examples or defaults.', 'I valori mostrati sono esempi o predefiniti.') })]));
    host.appendChild(h('div', { class: 'ys-ctl' }, [sg, search])); host.appendChild(list); host.appendChild(h('p', {})); host.appendChild(out);
    draw(); drawOut();
  };

  /* ---------- troubleshooting: symptom picker ---------- */
  LABS.symptom = function (host) {
    var S = [
      [t('“Server unreachable” in the app', '«Server irraggiungibile» nell’app'), t('The phone does not reach the API: VPN off, API not running, wrong address or port, or a firewall.', 'Il telefono non raggiunge l’API: VPN spenta, API non avviata, indirizzo o porta errati, oppure un firewall.'), 'ss -ltn | grep 8765\ncurl -k https://VPN_ADDRESS:8765/api/v1/status   # ' + t('401 means it answers', '401 vuol dire che risponde')],
      [t('“The collector is not sampling”', '«Il collector non campiona»'), t('The API serves the last saved sample: the collector is stopped, or runs under another account or profile.', 'L’API serve l’ultimo campione salvato: il collector è fermo, oppure gira con un altro account o profilo.'), 'systemctl --user status ysocial-monitor@study\njournalctl --user -u ysocial-monitor@study -n 40\nysocial-monitor --profile study snapshot --cached'],
      [t('Certificate error', 'Errore di certificato'), t('The certificate changed, or the profile does not point to it. Restart serve, compare the fingerprint it prints, then edit the server in the app.', 'Il certificato è cambiato, o il profilo non lo indica. Riavvia serve, confronta l’impronta che stampa, poi modifica il server nell’app.'), 'ysocial-monitor --profile study serve'],
      [t('No Statistics entry', 'Manca la voce Statistiche'), t('The SimulationShelf plugin is not found, or the server runs an older monitor.', 'Il plugin SimulationShelf non viene trovato, o sul server c’è un monitor vecchio.'), 'ysocial-stats --profile study check\nysocial-monitor --version'],
      [t('YSocial web page does not open or answer', 'La pagina web di YSocial non si apre o non risponde'), t('By default YSocial listens on localhost only. If it stopped answering, use “Close stuck connections” in the app (needs web_restart).', 'In modo predefinito YSocial ascolta solo su localhost. Se ha smesso di rispondere, usa «Chiudi le connessioni appese» nell’app (serve web_restart).'), 'ysocial-status'],
      [t('“Errno 17 File exists” on init', '«Errno 17 File exists» con init'), t('The profile already exists: init never overwrites. Edit it, or pick another name.', 'Il profilo esiste già: init non sovrascrive mai. Modificalo, o scegli un altro nome.'), 'ysocial-monitor profiles']
    ];
    var out = h('div', { class: 'ys-out' });
    function draw(i) { out.textContent = ''; out.appendChild(h('div', { class: 'ys-msg is-warn', text: S[i][1] })); out.appendChild(code(S[i][2])); }
    var sel = select(t('What do you see?', 'Che cosa vedi?'), S.map(function (s, i) { return [String(i), s[0]]; }), '0', function (v) { draw(+v); });
    shell(host, t('Find the cause', 'Trova la causa'), [sel], out); draw(0);
  };

  /* ---------- boot ---------- */
  function boot() {
    Array.prototype.forEach.call(doc.querySelectorAll('.ys-lab[data-lab]'), function (el) {
      var f = LABS[el.getAttribute('data-lab')];
      if (!f) return;
      try { f(el); } catch (e) { el.textContent = 'Interactive explainer unavailable.'; if (window.console) console.error(e); }
    });
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', boot); else boot();
})();
