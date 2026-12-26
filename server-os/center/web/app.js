/* Gibeon Server Center – Oberfläche (ohne Fremdbibliotheken). */
"use strict";

const app = document.getElementById("app");
const toastEl = document.getElementById("toast");
const dialog = document.getElementById("dialog");
const dialogInhalt = document.getElementById("dialog-inhalt");
let zustand = {};
let ansichtTimer = null;
let ansichtNr = 0;

// ---------------------------------------------------------------- Helfer

function esc(t) {
  return String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function groesse(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return n + " B";
  const einheiten = ["KB", "MB", "GB", "TB"];
  let w = n / 1024, i = 0;
  while (w >= 1024 && i < einheiten.length - 1) { w /= 1024; i++; }
  return w.toLocaleString("de-DE", { maximumFractionDigits: w < 10 ? 1 : 0 }) + " " + einheiten[i];
}

function dauer(sek) {
  const t = Math.floor(sek / 86400), h = Math.floor((sek % 86400) / 3600), m = Math.floor((sek % 3600) / 60);
  if (t > 0) return t === 1 ? "1 Tag" : t + " Tagen";
  if (h > 0) return h + " Std. " + m + " Min.";
  return m + " Min.";
}

function zeit(unix) {
  if (!unix) return "–";
  const d = new Date(unix * 1000), heute = new Date();
  const uhr = d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  if (d.toDateString() === heute.toDateString()) return "heute " + uhr;
  return d.toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" }) + " " + uhr;
}

function toast(text, fehler = false) {
  toastEl.textContent = text;
  toastEl.classList.toggle("fehler", fehler);
  toastEl.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => { toastEl.hidden = true; }, fehler ? 7000 : 3500);
}

async function api(methode, pfad, daten) {
  const opt = { method: methode, headers: { "X-Gibeon": "1" }, credentials: "same-origin" };
  if (daten !== undefined) {
    opt.headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(daten);
  }
  const r = await fetch(pfad, opt);
  // Nach einem Server-Update: Seite neu laden, damit Formulare und Knöpfe zur neuen Version passen
  const stand = r.headers.get("X-Gibeon-Stand");
  if (stand) {
    if (window.gibeonStand === undefined) window.gibeonStand = stand;
    else if (stand !== window.gibeonStand) { location.reload(); throw new Error("Server Center wurde aktualisiert."); }
  }
  let inhalt = {};
  try { inhalt = await r.json(); } catch (e) { inhalt = {}; }
  if (r.status === 401 && !pfad.endsWith("/anmelden")) {
    zeigeAnmeldung();
    throw new Error("Bitte anmelden.");
  }
  if (!r.ok) throw new Error(inhalt.fehler || "Fehler " + r.status);
  return inhalt;
}

async function versuche(fn, erfolg) {
  try {
    const e = await fn();
    if (erfolg) toast(erfolg);
    return e;
  } catch (e) {
    toast(e.message, true);
    return undefined;
  }
}

/** Verbindet Knöpfe und Felder mit data-a="name" mit Funktionen. */
function binde(wurzel, aktionen) {
  wurzel.querySelectorAll("[data-a]").forEach((el) => {
    const fn = aktionen[el.dataset.a];
    if (!fn) return;
    const ereignis = el.tagName === "FORM" ? "submit" : (el.tagName === "SELECT" || el.type === "file" || el.type === "checkbox") ? "change" : "click";
    el.addEventListener(ereignis, (ev) => { if (ereignis === "submit") ev.preventDefault(); fn(el, ev); });
  });
}

function oeffneDialog(html, aktionen = {}) {
  dialogInhalt.innerHTML = html;
  binde(dialogInhalt, { schliessen: () => dialog.close(), ...aktionen });
  if (!dialog.open) dialog.showModal();
}

function frage(titel, text, knopf = "Ja", gefahr = false) {
  return new Promise((ok) => {
    oeffneDialog(`<h2>${esc(titel)}</h2><p class="leise">${esc(text)}</p>
      <div class="reihe" style="justify-content:flex-end"><button data-a="nein">Abbrechen</button>
      <button class="${gefahr ? "gefahr" : "haupt"}" data-a="ja">${esc(knopf)}</button></div>`,
      { nein: () => { dialog.close(); ok(false); }, ja: () => { dialog.close(); ok(true); } });
  });
}

/** Zeigt einen laufenden Auftrag (Installation, Update …) mit Protokoll. */
function auftrag(jid, titel, fertig) {
  oeffneDialog(`<div class="titel" style="display:flex;justify-content:space-between;align-items:center;gap:12px">
      <h2>${esc(titel)}</h2><span class="marke-klein" id="auftrag-status">läuft …</span></div>
    <div class="konsole"><pre id="auftrag-log">Wird gestartet …</pre></div>
    <div class="reihe" style="justify-content:flex-end"><button data-a="schliessen">Schließen</button></div>`);
  const pruefe = async () => {
    let job;
    try { job = await api("GET", "/api/auftrag/" + jid); } catch (e) { return; }
    const log = document.getElementById("auftrag-log"), st = document.getElementById("auftrag-status");
    if (!log) return;
    log.textContent = job.log || "…";
    log.scrollTop = log.scrollHeight;
    if (job.status === "laeuft") { setTimeout(pruefe, 1000); return; }
    st.textContent = job.status === "fertig" ? "Fertig" : "Fehlgeschlagen";
    st.className = "marke-klein " + (job.status === "fertig" ? "gut" : "warn");
    if (fertig) fertig(job.status === "fertig");
  };
  pruefe();
}

const ICONS = {
  uebersicht: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  shop: '<path d="M4 7h16l-1.5 12h-13z"/><path d="M9 7a3 3 0 0 1 6 0"/>',
  webseiten: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  skripte: '<path d="M8 8l-4 4 4 4M16 8l4 4-4 4"/>',
  freigaben: '<path d="M3 7.5A1.5 1.5 0 0 1 4.5 6H9l2 2h8.5A1.5 1.5 0 0 1 21 9.5v8a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z"/><circle cx="16" cy="14" r="1.6"/><path d="M13.2 17.5a2.8 2.8 0 0 1 5.6 0"/>',
  datenbanken: '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
  abmelden: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  remote: '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/><path d="M12 6.5v3"/><path d="M9.6 7.8a3.4 3.4 0 1 0 4.8 0"/>',
  system: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
};
const SEITEN = [["uebersicht", "Übersicht"], ["shop", "Shop"], ["webseiten", "Webseiten"], ["skripte", "Skripte"], ["freigaben", "Freigaben"], ["datenbanken", "Datenbanken"], ["remote", "Gibeon Remote"], ["system", "System"]];
const icon = (n) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[n]}</svg>`;

// ---------------------------------------------------------------- Anmeldung

async function start() {
  try {
    zustand = await api("GET", "/api/zustand");
  } catch (e) {
    app.innerHTML = `<div class="mitte-seite"><div class="leer">Server Center nicht erreichbar. Neuer Versuch in 5 Sekunden …</div></div>`;
    setTimeout(start, 5000);
    return;
  }
  if (!zustand.eingerichtet) return zeigeEinrichtung();
  if (!zustand.angemeldet) return zeigeAnmeldung();
  zeigeGeruest();
}

function anmeldeRahmen(inhalt) {
  return `<div class="mitte-seite"><div class="anmeldung"><form class="karte hell" data-a="senden">
    <div class="marke"><img src="logo.svg" width="40" height="40" alt=""><div><b>Gibeon OS Server</b><span>Server Center</span></div></div>
    ${inhalt}</form></div></div>`;
}

function zeigeEinrichtung() {
  stoppeTimer();
  app.innerHTML = anmeldeRahmen(`
    <h1 style="font-size:24px">Willkommen</h1>
    <p class="leise" style="margin:0">Lege ein Passwort für das Server Center fest. Damit meldest du dich am Server und von deinem PC oder Handy aus an.</p>
    ${zustand.lokal ? "" : `<label class="feld">Einrichtungscode (steht am Bildschirm des Servers)<input type="text" name="code" inputmode="numeric" autocomplete="one-time-code" required></label>`}
    <label class="feld">Neues Passwort (mindestens 8 Zeichen)<input type="password" name="passwort" autocomplete="new-password" minlength="8" required></label>
    <label class="feld">Passwort wiederholen<input type="password" name="passwort2" autocomplete="new-password" minlength="8" required></label>
    <button class="haupt gross" type="submit">Einrichten</button>`);
  binde(app, {
    senden: async (form) => {
      const f = new FormData(form);
      if (f.get("passwort") !== f.get("passwort2")) return toast("Die Passwörter stimmen nicht überein.", true);
      const ok = await versuche(() => api("POST", "/api/einrichten", { passwort: f.get("passwort"), code: f.get("code") || "" }));
      if (ok) start();
    },
  });
}

function zeigeAnmeldung() {
  stoppeTimer();
  app.innerHTML = anmeldeRahmen(`
    <h1 style="font-size:24px">Anmelden</h1>
    <label class="feld">Passwort<input type="password" name="passwort" autocomplete="current-password" required autofocus></label>
    <label class="haken"><input type="checkbox" name="bleiben" ${zustand.lokal ? "checked" : ""}> Angemeldet bleiben (30 Tage)</label>
    <button class="haupt gross" type="submit">Anmelden</button>`);
  binde(app, {
    senden: async (form) => {
      const f = new FormData(form);
      const ok = await versuche(() => api("POST", "/api/anmelden", { passwort: f.get("passwort"), angemeldet_bleiben: !!f.get("bleiben") }));
      if (ok) start();
    },
  });
}

// ---------------------------------------------------------------- Gerüst und Navigation

function zeigeGeruest() {
  app.innerHTML = `<div class="geruest">
    <nav class="leiste" aria-label="Hauptmenü">
      <div class="marke"><img src="logo.svg" width="38" height="38" alt="Gibeon OS Server"><div><b>Gibeon OS Server</b><span id="codename"></span></div></div>
      <div class="menue">${SEITEN.map(([id, name]) => `<a href="#${id}" data-seite="${id}">${icon(id)}${name}</a>`).join("")}</div>
      <div class="geraetebox"><span class="leise klein" id="geraet-name">Server</span><span class="mono klein" id="geraet-ip"></span></div>
      <div class="leiste-unten"><a href="#" data-a="abmelden">${icon("abmelden")}Abmelden</a></div>
    </nav>
    <main class="inhalt" id="inhalt"></main></div>`;
  binde(app, {
    abmelden: async (el, ev) => { ev.preventDefault(); await versuche(() => api("POST", "/api/abmelden", {})); start(); },
  });
  const sys = zustand.system || "";
  document.getElementById("codename").textContent = sys.replace(/^Gibeon OS( Server)?\s*/, "");
  if (zustand.hostname) document.getElementById("geraet-name").textContent = zustand.hostname + ".local";
  zeigeAnsicht();
}

window.addEventListener("hashchange", () => { if (document.getElementById("inhalt")) zeigeAnsicht(); });

function stoppeTimer() { clearInterval(ansichtTimer); ansichtTimer = null; }

function zeigeAnsicht() {
  stoppeTimer();
  ansichtNr++;
  const id = (location.hash || "#uebersicht").slice(1).split("/")[0];
  const seite = ANSICHTEN[id] ? id : "uebersicht";
  document.querySelectorAll(".menue a").forEach((a) => {
    if (a.dataset.seite === seite) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  const inhalt = document.getElementById("inhalt");
  inhalt.innerHTML = `<div class="leer">Wird geladen …</div>`;
  ANSICHTEN[seite](inhalt, ansichtNr);
}

const aktuell = (nr) => nr === ansichtNr;

// ---------------------------------------------------------------- Übersicht

// angezeigtes FTP-Passwort (bleibt beim Neuzeichnen der Übersicht alle 5 Sekunden sichtbar)
let ftpOffen = null;

function ftpKarte(f, ip, host) {
  const zeile = (titel, wert, a) => `<div class="zeile"><div class="mitte"><span class="leise klein">${titel}</span><span class="mono">${esc(wert)}</span></div>
    ${a ? `<button data-a="kopieren" data-wert="${esc(wert)}">Kopieren</button>` : ""}</div>`;
  if (!f.eingerichtet) return `<section class="karte"><div class="titel"><h2>FTP-Zugang</h2></div>
    <div class="leer">Mit einem FTP-Programm (SFTP) Webseiten und Skripte in den www-Ordner hochladen – mit eigenem Benutzer und Passwort.
      <div style="margin-top:12px"><button class="haupt" data-a="ftp-einrichten">FTP-Zugang einrichten</button></div></div></section>`;
  return `<section class="karte"><div class="titel"><h2>FTP-Zugang</h2>
      <span class="reihe">${f.ssh ? `<span class="marke-klein gut">Bereit</span>` : `<span class="marke-klein warn">Fernzugang aus</span>`}
      <button class="haupt" data-a="ftp-schnell" data-host="${esc(ip || host)}" title="Öffnet das FTP-Programm von Gibeon OS und verbindet sofort">Schnell verbinden</button></span></div>
    ${f.ssh ? "" : `<div class="reihe klein" style="color:var(--warn)">Der Fernzugang (SSH) ist aus – so kommt kein FTP-Programm rein. <button data-a="ssh-an">Einschalten</button></div>`}
    <div>
      ${zeile("Adresse (Server)", ip || host, true)}
      ${ip ? zeile("oder", host, true) : ""}
      ${zeile("Protokoll und Port", f.protokoll + " · Port " + f.port, false)}
      ${zeile("Benutzername", f.benutzer, true)}
      <div class="zeile"><div class="mitte"><span class="leise klein">Passwort</span><span class="mono">${ftpOffen ? esc(ftpOffen) : "••••••••••••"}</span></div>
        <span class="reihe">${ftpOffen ? `<button data-a="kopieren" data-wert="${esc(ftpOffen)}">Kopieren</button>` : ""}
        <button data-a="ftp-zeigen">${ftpOffen ? "Verbergen" : "Anzeigen"}</button><button data-a="ftp-neu">Neues Passwort</button></span></div>
    </div>
    <span class="leise klein">Das Programm landet direkt im www-Ordner (alle Webseiten). Aus dem Internet geht das nur, wenn im Router Port ${f.port} zum Server weitergeleitet ist.</span></section>`;
}

async function uebersicht(el, nr) {
  const zeichne = async () => {
    let d;
    try { d = await api("GET", "/api/uebersicht"); } catch (e) { return; }
    if (!aktuell(nr)) return;
    const a = d.auslastung;
    const ip = (d.geraet.adressen[0] || {}).adresse || "";
    document.getElementById("geraet-name").textContent = d.geraet.hostname + ".local";
    document.getElementById("geraet-ip").textContent = ip;
    const alleLaufen = d.dienste.every((x) => x.aktiv || x.name === "sshd");
    const prozent = (x, y) => (y ? Math.round((100 * x) / y) : 0);
    const anzahl = d.dienste.filter((x) => x.aktiv).length;
    const ring = (name, zahl, unter, p) => `<div class="ring"><div class="scheibe" style="--p:${Math.max(0, Math.min(100, p))}%" role="img" aria-label="${name}: ${zahl}">
        <div class="innen"><b>${zahl}</b><span>${unter}</span></div></div>${name}</div>`;
    el.innerHTML = `
      <section class="status">
        <div class="text">
          <span class="status-chip ${alleLaufen ? "" : "warn"}"><span class="punkt ${alleLaufen ? "gut" : "warn"}"></span>${alleLaufen ? (anzahl === 1 ? "Der Dienst läuft" : `Alle ${anzahl} Dienste laufen`) : "Nicht alle Dienste laufen"}</span>
          <h1>${alleLaufen ? "Alles läuft rund" : "Bitte einmal nachsehen"}</h1>
          <div class="leise">${esc(d.geraet.hostname)}.local${ip ? ` · <span class="mono">${esc(ip)}</span>` : ""} · läuft seit ${dauer(a.laufzeit)}</div>
          <div class="reihe" style="margin-top:6px"><a class="knopf haupt gross" href="#webseiten">Neue Webseite</a><button class="gross" data-a="www">www-Ordner</button><a class="knopf gross" href="#system">Updates prüfen</a></div>
        </div>
        <div class="ringe">
          ${ring("Prozessor", Math.round(a.cpu) + " %", "Last " + a.last.toLocaleString("de-DE"), a.cpu)}
          ${ring("Arbeitsspeicher", groesse(a.ram_belegt), "von " + groesse(a.ram_gesamt), prozent(a.ram_belegt, a.ram_gesamt))}
          ${ring("Speicherplatz", groesse(a.platz_belegt), "von " + groesse(a.platz_gesamt), prozent(a.platz_belegt, a.platz_gesamt))}
        </div>
      </section>
      <div class="raster" style="--min:340px">
        <section class="abschnitt"><div class="titel"><h2>Webseiten</h2><a href="#webseiten" class="klein">Alle ansehen</a></div>
          ${d.webseiten.length ? d.webseiten.map((s) => `<div class="seiten-karte"><span class="symbol" aria-hidden="true">${icon("webseiten")}</span>
            <div class="mitte"><span class="mono">${esc(s.adresse)}</span><span class="leise klein">${esc(artText(s))}</span></div>
            <span class="marke-klein ${s.laeuft ? "gut" : "warn"}">${s.art === "weiterleitung" ? "Extern" : s.laeuft ? "Online" : "Gestoppt"}</span></div>`).join("")
          : `<div class="karte leer">Noch keine Webseite. <a href="#webseiten">Jetzt anlegen</a></div>`}</section>
        <section class="abschnitt"><div class="titel"><h2>Dienste und Skripte</h2><a href="#shop" class="klein">Zum Shop</a></div>
          <div class="karte">
            <div class="reihe" style="gap:8px">${d.dienste.map((x) => `<span class="dienst" title="${esc(x.art)}"><span class="punkt ${x.aktiv ? "gut" : ""}"></span>${esc(x.name)}</span>`).join("")}</div>
            <div class="trenner"></div>
            ${d.skripte.length ? d.skripte.map((s) => `<div class="zeile"><div class="mitte"><span class="mono">${esc(s.datei)}</span><span class="leise klein">${esc(planText(s))}</span></div>
              ${ergebnisMarke(s.ergebnis)}</div>`).join("") : `<div class="leise klein">Noch keine geplanten Skripte. <a href="#skripte">Skript anlegen</a></div>`}
          </div></section>
        ${d.ftp ? ftpKarte(d.ftp, ip, d.geraet.hostname + ".local") : ""}
      </div>`;
    binde(el, {
      www: () => dateiDialog("webseiten", ""),
      kopieren: async (b) => {
        try { await navigator.clipboard.writeText(b.dataset.wert); toast("Kopiert"); }
        catch (e) { toast("Kopieren ging nicht – bitte markieren und mit Strg+C kopieren.", true); }
      },
      "ftp-einrichten": async () => {
        const r = await versuche(() => api("POST", "/api/ftp/einrichten", {}), "FTP-Zugang eingerichtet");
        if (r) { ftpOffen = (await api("GET", "/api/ftp/passwort")).passwort; zeichne(); }
      },
      "ftp-zeigen": async () => {
        if (ftpOffen) ftpOffen = null;
        else { const r = await versuche(() => api("GET", "/api/ftp/passwort")); if (!r) return; ftpOffen = r.passwort; }
        zeichne();
      },
      "ftp-neu": async () => {
        if (!(await frage("Neues Passwort?", "Der FTP-Zugang bekommt ein neues, zufälliges Passwort. Das alte gilt dann nicht mehr – auch nicht in deinem FTP-Programm.", "Neues Passwort"))) return;
        const r = await versuche(() => api("POST", "/api/ftp/einrichten", {}), "Neues Passwort festgelegt");
        if (r) { ftpOffen = (await api("GET", "/api/ftp/passwort")).passwort; zeichne(); }
      },
      "ftp-schnell": async (b) => {
        const r = await versuche(() => api("GET", "/api/ftp/passwort"));
        if (!r) return;
        const host = b.dataset.host.includes(":") ? `[${b.dataset.host}]` : b.dataset.host;
        toast("Das FTP-Programm von Gibeon OS öffnet sich und verbindet …");
        location.href = `sftp://${encodeURIComponent(r.benutzer)}:${encodeURIComponent(r.passwort)}@${host}:${d.ftp.port}`;
      },
      "ssh-an": async () => { if (await versuche(() => api("POST", "/api/system/ssh", { an: true }), "Fernzugang eingeschaltet")) zeichne(); },
    });
  };
  await zeichne();
  if (aktuell(nr)) ansichtTimer = setInterval(zeichne, 5000);
}

function artText(s) {
  if (s.art === "weiterleitung") return "Weiterleitung an " + s.ziel;
  const art = { statisch: "Statische Seite", php: "PHP", python: "Python", node: "Node.js" }[s.art];
  return art + (s.datenbank ? " · MariaDB" : "") + (s.https ? " · HTTPS" : " · nur HTTP");
}

function ergebnisMarke(e) {
  const m = { erfolgreich: ["gut", "Erfolgreich"], fehler: ["warn", "Fehler"], laeuft: ["", "Läuft"], "noch nie": ["", "Noch nie gelaufen"] }[e] || ["", e];
  return `<span class="marke-klein ${m[0]}">${m[1]}</span>`;
}

// ---------------------------------------------------------------- Shop

let shopFilter = "Alle";
let shopSuche = "";

async function shopAnsicht(el, nr) {
  let liste;
  try { liste = await api("GET", "/api/shop"); } catch (e) { el.innerHTML = `<div class="leer">${esc(e.message)}</div>`; return; }
  if (!aktuell(nr)) return;
  const zeichne = () => {
    const sichtbar = liste.filter((x) => (shopFilter === "Alle" || x.art === shopFilter) &&
      (!shopSuche || (x.name + " " + x.text).toLowerCase().includes(shopSuche.toLowerCase())));
    el.innerHTML = `
      <div class="kopf"><div><h1>Shop</h1><div class="unter">Programmiersprachen, Datenbanken, Dienste und fertige Anwendungen mit einem Klick installieren.</div></div></div>
      <div class="reihe"><input type="search" placeholder="Erweiterungen suchen" aria-label="Erweiterungen suchen" value="${esc(shopSuche)}" data-a="suche" style="flex:1 1 280px;width:auto">
        <div class="chips">${["Alle", "Sprachen", "Datenbanken", "Dienste", "Anwendungen", ...(liste.some((x) => x.port) ? ["Spiele"] : [])].map((n) => `<button data-a="filter" data-wert="${n}" aria-pressed="${n === shopFilter}">${n}</button>`).join("")}</div></div>
      <div class="raster">${sichtbar.map((x) => `<article class="karte">
        <div class="reihe" style="flex-wrap:nowrap;gap:14px"><div class="symbol">${esc(x.kurz)}</div>
          <div style="flex:1;min-width:0"><h3>${esc(x.name)}</h3><span class="leise klein">${esc(x.art)}</span></div></div>
        <div class="klein" style="color:var(--text-2);line-height:1.45">${esc(x.text)}</div>
        <div class="reihe" style="margin-top:auto">
          ${x.anwendung && x.installiert
            ? `<span class="klein" style="flex:1;color:var(--gut)">Installiert${x.version ? " · " + esc(x.version) : ""}${x.neu ? `<br><b style="color:var(--akzent,#4f5be3)">Neue Version ${esc(x.neu)} verfügbar</b>` : ""}</span>
               ${x.adressen.map((a) => `<a class="knopf" href="${a.https ? "https" : "http"}://${esc(a.adresse)}" target="_blank" rel="noopener">Öffnen</a>`).join("")}
               ${x.aktualisierbar ? `<button data-a="aktualisieren" data-id="${x.id}"${x.neu ? ' class="haupt"' : ""} title="Neueste Fassung von GitHub holen – Beiträge, Mitglieder und Einstellungen bleiben">Aktualisieren</button>` : ""}
               <button data-a="entfernen" data-id="${x.id}">Entfernen</button>`
            : x.installiert
            ? `<span class="klein" style="flex:1;color:var(--gut)">${x.grund ? "Fest im System" : "Installiert"}${x.version ? " · " + esc(x.version) : ""}</span>
               ${x.port ? `<a class="knopf" href="${location.protocol === "https:" ? "http:" : location.protocol}//${location.hostname}:${x.port}/" target="_blank" rel="noopener">Öffnen</a>
                 <button data-a="installieren" data-id="${x.id}" title="Neueste Version aus GitHub holen">Aktualisieren</button>` : ""}
               ${x.grund ? "" : `<button data-a="entfernen" data-id="${x.id}">Entfernen</button>`}`
            : x.nach_neustart
            ? `<span class="klein" style="flex:1;color:var(--text-2)">Installiert – aktiv nach dem nächsten Neustart (System)</span>`
            : `<span class="klein leise" style="flex:1">${x.anwendung ? "Als Webseite oder im Unterordner" : x.braucht ? "braucht " + esc(x.braucht) : "Nicht installiert"}</span>
               <button class="haupt" data-a="installieren" data-id="${x.id}">Installieren</button>`}
        </div></article>`).join("") || `<div class="leer">Nichts gefunden.</div>`}</div>`;
    binde(el, {
      filter: (b) => { shopFilter = b.dataset.wert; zeichne(); },
      installieren: async (b) => {
        const x = liste.find((y) => y.id === b.dataset.id);
        if (x.webseite) { webseiteDialog(x, () => { if (aktuell(nr)) shopAnsicht(el, nr); }); return; }
        if (x.anwendung) { anwendungDialog(x, () => { if (aktuell(nr)) shopAnsicht(el, nr); }); return; }
        const r = await versuche(() => api("POST", `/api/shop/${b.dataset.id}/installieren`, {}));
        if (r) auftrag(r.auftrag, "Installation", () => { if (aktuell(nr)) shopAnsicht(el, nr); });
      },
      aktualisieren: async (b) => {
        const r = await versuche(() => api("POST", `/api/shop/${b.dataset.id}/aktualisieren`, {}));
        if (r) auftrag(r.auftrag, "Aktualisieren", () => { if (aktuell(nr)) shopAnsicht(el, nr); });
      },
      entfernen: async (b) => {
        const x = liste.find((y) => y.id === b.dataset.id);
        const spiel = x?.port;
        const text = x?.webseite
          ? "Die Dateien der Gibeon-OS-Webseite werden entfernt. Eigene Dateien und Anwendungen in Unterordnern (z. B. das Forum) bleiben."
          : x?.anwendung
          ? "Die Webseite wird mit allen Dateien gelöscht. Die Datenbank mit allen Beiträgen bleibt erhalten und lässt sich unter „Datenbanken“ löschen."
          : spiel ? "Das Spiel wird beendet und der Port geschlossen. Konten, Strecken und Grafiken bleiben auf dem Server."
          : "Die Erweiterung wird beim nächsten Neustart entfernt. Webseiten und Skripte, die sie brauchen, laufen dann nicht mehr.";
        if (!(await frage("Entfernen?", text, "Entfernen", true))) return;
        const r = await versuche(() => api("POST", `/api/shop/${b.dataset.id}/entfernen`, {}));
        if (r) auftrag(r.auftrag, "Entfernen", () => { if (aktuell(nr)) shopAnsicht(el, nr); });
      },
    });
    const suche = el.querySelector("[data-a=suche]");
    suche.addEventListener("input", () => {
      shopSuche = suche.value;
      const pos = suche.selectionStart;
      zeichne();
      const neu = el.querySelector("[data-a=suche]");
      neu.focus();
      neu.setSelectionRange(pos, pos);
    });
  };
  zeichne();
}

async function webseiteDialog(x, fertig) {
  // Die Gibeon-OS-Webseite: in eine vorhandene Webseite übernehmen (z. B. creaos.duckdns.org – das Forum
  // kommt dann in deren Unterordner /forum) oder als neue Webseite mit eigener Adresse.
  let seiten = [];
  try { seiten = (await api("GET", "/api/webseiten")).filter((s) => (s.art === "statisch" || s.art === "php") && !s.eltern); } catch (e) { seiten = []; }
  const wahl = seiten.length ? "vorhanden" : "eigen";
  oeffneDialog(`<form class="karte" style="padding:0" data-a="los"><h2>${esc(x.name)} installieren</h2>
    <p class="leise klein" style="margin:0">Die Webseite kommt von GitHub, neue Fassungen holt der Server danach selbst (alle 30 Minuten). Eigene Dateien bleiben unangetastet.</p>
    <div class="feld"><span class="leise klein">Wohin?</span><div class="segment">
      <button type="button" data-a="wo" data-wert="vorhanden" aria-pressed="${wahl === "vorhanden"}" ${seiten.length ? "" : "disabled"}>In eine vorhandene Webseite</button>
      <button type="button" data-a="wo" data-wert="eigen" aria-pressed="${wahl === "eigen"}">Neue Webseite</button></div></div>
    <div data-teil="vorhanden" ${wahl === "vorhanden" ? "" : "hidden"}>
      <label class="feld">Webseite<select name="seite">${seiten.map((s) => `<option value="${esc(s.name)}">${esc(s.adresse)}</option>`).join("")}</select></label>
    </div>
    <div data-teil="eigen" ${wahl === "eigen" ? "" : "hidden"}>
      <label class="feld">Adresse<input type="text" name="adresse" placeholder="gibeon.duckdns.org" autocomplete="off" ${wahl === "eigen" ? "required" : ""}></label>
      <label class="haken"><input type="checkbox" name="https" checked> HTTPS automatisch einrichten</label>
    </div>
    <p class="leise klein" style="margin:0">Das Forum der Webseite ist das Klassik Neo Forum: im Shop installieren und als Unterordner „forum“ dieser Webseite anlegen.</p>
    <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="haupt" type="submit">Installieren</button></div></form>`, {
    wo: (b) => {
      const form = b.closest("form");
      form.querySelectorAll("[data-a=wo]").forEach((k) => k.setAttribute("aria-pressed", String(k === b)));
      form.querySelectorAll("[data-teil]").forEach((t) => { t.hidden = t.dataset.teil !== b.dataset.wert; });
      form.adresse.required = b.dataset.wert === "eigen";
    },
    los: async (form) => {
      const f = new FormData(form);
      const vorhanden = form.querySelector("[data-a=wo][aria-pressed=true]")?.dataset.wert === "vorhanden";
      const daten = vorhanden ? { seite: f.get("seite") } : { adresse: f.get("adresse").trim(), https: !!f.get("https") };
      const r = await versuche(() => api("POST", `/api/shop/${x.id}/installieren`, daten));
      if (r) { dialog.close(); auftrag(r.auftrag, "Installation", fertig); }
    },
  });
}

async function anwendungDialog(x, fertig) {
  if (x.webseite) return webseiteDialog(x, fertig);   // die Gibeon-OS-Webseite braucht kein Admin-Konto
  // Wohin? Eigene Adresse (z. B. forum.duckdns.org) oder ein Unterordner einer vorhandenen Webseite
  // (z. B. creaos.duckdns.org/forum) – dann braucht es keine weitere DuckDNS-Adresse.
  let seiten = [];
  try { seiten = (await api("GET", "/api/webseiten")).filter((s) => (s.art === "statisch" || s.art === "php") && !s.eltern); } catch (e) { seiten = []; }
  const wahl = seiten.length ? "unter" : "eigen";
  oeffneDialog(`<form class="karte" style="padding:0" data-a="los"><h2>${esc(x.name)} installieren</h2>
    <p class="leise klein" style="margin:0">Das Forum bekommt eine eigene Datenbank. Fehlt PHP noch, wird es gleich mit installiert.</p>
    <div class="feld"><span class="leise klein">Wo soll es erreichbar sein?</span><div class="segment">
      <button type="button" data-a="wo" data-wert="unter" aria-pressed="${wahl === "unter"}" ${seiten.length ? "" : "disabled"}>In einem Unterordner</button>
      <button type="button" data-a="wo" data-wert="eigen" aria-pressed="${wahl === "eigen"}">Eigene Adresse</button></div></div>
    <div data-teil="unter" ${wahl === "unter" ? "" : "hidden"}>
      <label class="feld">Webseite<select name="eltern">${seiten.map((s) => `<option value="${esc(s.name)}">${esc(s.adresse)}</option>`).join("")}</select></label>
      <label class="feld">Unterordner<input type="text" name="pfad" value="forum" pattern="[a-z0-9][a-z0-9-]{0,30}" autocomplete="off"></label>
      <p class="leise klein" data-vorschau style="margin:0"></p>
    </div>
    <div data-teil="eigen" ${wahl === "eigen" ? "" : "hidden"}>
      <label class="feld">Adresse<input type="text" name="adresse" placeholder="forum.duckdns.org" autocomplete="off" ${wahl === "eigen" ? "required" : ""}></label>
      <label class="haken"><input type="checkbox" name="https" checked> HTTPS automatisch einrichten</label>
    </div>
    <label class="feld">Name des Forums<input type="text" name="forum" value="Community" maxlength="100"></label>
    <label class="feld">Admin-Benutzername<input type="text" name="admin" required minlength="3" maxlength="40" autocomplete="off"></label>
    <label class="feld">Admin-E-Mail<input type="email" name="email" required autocomplete="off"></label>
    <label class="feld">Admin-Passwort (mind. 8 Zeichen)<input type="password" name="passwort" required minlength="8" autocomplete="new-password"></label>
    <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="haupt" type="submit">Installieren</button></div></form>`, {
    wo: (b) => {
      const form = b.closest("form");
      form.querySelectorAll("[data-a=wo]").forEach((k) => k.setAttribute("aria-pressed", String(k === b)));
      form.querySelectorAll("[data-teil]").forEach((t) => { t.hidden = t.dataset.teil !== b.dataset.wert; });
      form.adresse.required = b.dataset.wert === "eigen";
    },
    los: async (form) => {
      const f = new FormData(form);
      const unter = form.querySelector("[data-a=wo][aria-pressed=true]")?.dataset.wert === "unter";
      const daten = { forum: f.get("forum"), admin: f.get("admin").trim(), email: f.get("email").trim(), passwort: f.get("passwort") };
      if (unter) Object.assign(daten, { eltern: f.get("eltern"), pfad: (f.get("pfad") || "").trim() });
      else Object.assign(daten, { adresse: f.get("adresse").trim(), https: !!f.get("https") });
      const r = await versuche(() => api("POST", `/api/shop/${x.id}/installieren`, daten));
      if (r) { dialog.close(); auftrag(r.auftrag, "Installation", fertig); }
    },
  });
  // Vorschau der fertigen Adresse
  const form = document.querySelector("dialog form[data-a=los]");
  const vorschau = () => {
    const s = seiten.find((y) => y.name === form.eltern?.value);
    const el = form.querySelector("[data-vorschau]");
    if (el && s) el.textContent = `Erreichbar unter ${s.https ? "https" : "http"}://${s.adresse}/${(form.pfad.value || "").trim()}`;
  };
  form?.addEventListener("input", vorschau);
  vorschau();
}

// ---------------------------------------------------------------- Webseiten

const neueSeite = { art: "lokal", backend: "statisch" };

async function webseitenAnsicht(el, nr) {
  let seiten;
  try { seiten = await api("GET", "/api/webseiten"); } catch (e) { el.innerHTML = `<div class="leer">${esc(e.message)}</div>`; return; }
  if (!aktuell(nr)) return;
  const lokal = neueSeite.art === "lokal";
  el.innerHTML = `
    <div class="kopf"><div><h1>Webseiten</h1><div class="unter">Caddy verteilt alle Anfragen von außen nach Adresse.</div></div>
      <div class="reihe"><button class="haupt gross" data-a="www">www-Ordner öffnen</button></div></div>
    <div class="spalten">
      <div class="haupt">${seiten.length ? seiten.map((s) => `<article class="karte">
        <div class="reihe" style="flex-wrap:nowrap"><span class="punkt ${s.laeuft ? "gut" : "warn"}" style="width:10px;height:10px"></span>
          <a class="mono" style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;font-size:16px;color:var(--text)" href="${s.https ? "https" : "http"}://${esc(s.adresse)}" target="_blank" rel="noopener">${esc(s.adresse)}</a>${s.domains && s.domains.length ? `<span class="leise klein" style="white-space:nowrap">${s.umleiten ? "sichtbar als" : "auch unter"} ${esc(s.domains.join(", "))}</span>` : ""}
          <span class="marke-klein">${s.art === "weiterleitung" ? "Weiterleitung" : "Auf dem Server"}</span></div>
        <div class="felder">
          ${s.art === "weiterleitung" ? `<div><span>Ziel</span><span class="mono">${esc(s.ziel)}</span></div>`
            : `<div><span>Ordner</span><span class="mono">${esc(s.ordner)}</span></div><div><span>Backend</span><span>${esc(artText(s).split(" · ")[0])}</span></div>`}
          ${s.start ? `<div><span>Startbefehl</span><span class="mono">${esc(s.start)}</span></div>` : ""}
          ${s.datenbank ? `<div><span>Datenbank</span><span class="mono">${esc(s.datenbank.name)}</span></div>` : ""}
          <div><span>HTTPS</span><span style="color:${s.https ? "var(--gut)" : "var(--text-3)"}">${s.https ? "Aktiv" : "Aus (nur HTTP)"}</span></div>
          <div><span>Zustand</span><span>${s.aktiv === false ? "Abgeschaltet" : s.laeuft ? "Läuft" : "Gestoppt"}</span></div>
        </div>
        <div class="reihe">
          ${s.art !== "weiterleitung" ? `<button data-a="dateien" data-name="${s.name}">Dateien</button>` : ""}
          <button data-a="bearbeiten" data-name="${s.name}">Bearbeiten</button>
          <button data-a="protokoll" data-name="${s.name}">${s.art === "python" || s.art === "node" ? "Protokoll" : "Zugriffe"}</button>
          ${s.art === "python" || s.art === "node" ? `<button data-a="neustart" data-name="${s.name}">Neu starten</button>` : ""}
          ${s.datenbank ? `<button data-a="zugang" data-name="${s.name}">Datenbank-Zugang</button>` : ""}
          <button class="gefahr" data-a="loeschen" data-name="${s.name}">Löschen</button>
        </div></article>`).join("") : `<div class="karte"><div class="leer">Noch keine Webseite. Lege rechts die erste an.</div></div>`}</div>
      <form class="karte hell seite" style="max-width:420px;flex-basis:340px" data-a="anlegen">
        <h2>Neue Webseite</h2>
        <div class="feld"><span class="leise klein">Art</span><div class="segment">
          <button type="button" data-a="art" data-wert="lokal" aria-pressed="${lokal}">Auf diesem Server</button>
          <button type="button" data-a="art" data-wert="weiterleitung" aria-pressed="${!lokal}">Weiterleitung</button></div></div>
        <label class="feld">Adresse<input type="text" name="adresse" placeholder="meine-seite.duckdns.org" required autocomplete="off"></label>
        ${lokal ? `<div class="feld"><span class="leise klein">Backend</span><div class="raster" style="--min:120px;gap:8px">
            ${[["statisch", "Statisch"], ["php", "PHP"], ["python", "Python"], ["node", "Node.js"]].map(([id, n]) =>
              `<button type="button" data-a="backend" data-wert="${id}" aria-pressed="${neueSeite.backend === id}" style="${neueSeite.backend === id ? "background:var(--akzent-zart);color:var(--akzent-tief)" : ""}">${n}</button>`).join("")}</div></div>
          ${neueSeite.backend === "python" || neueSeite.backend === "node" ? `<label class="feld">Startbefehl (die App lauscht auf $PORT)
            <input type="text" name="start" value="${neueSeite.backend === "python" ? "python3 app.py" : "node server.js"}" class="mono"></label>` : ""}
          <label class="haken"><input type="checkbox" name="datenbank"> Eigene MariaDB-Datenbank anlegen</label>`
        : `<label class="feld">Ziel im Heimnetz<input type="text" name="ziel" placeholder="192.168.4.35:80" required class="mono"></label>`}
        <label class="haken"><input type="checkbox" name="https" checked> HTTPS automatisch einrichten</label>
        <p class="leise klein" style="margin:0">HTTPS braucht eine echte Adresse (z. B. DuckDNS), die auf deinen Anschluss zeigt, und freigegebene Ports 80 und 443.</p>
        <button class="haupt gross" type="submit">Webseite anlegen</button>
      </form>
    </div>`;
  const neuLaden = () => { if (aktuell(nr)) webseitenAnsicht(el, nr); };
  binde(el, {
    art: (b) => { neueSeite.art = b.dataset.wert; neuLaden(); },
    backend: (b) => { neueSeite.backend = b.dataset.wert; neuLaden(); },
    anlegen: async (form) => {
      const f = new FormData(form);
      const daten = { adresse: f.get("adresse").trim(), https: !!f.get("https") };
      if (neueSeite.art === "weiterleitung") Object.assign(daten, { art: "weiterleitung", ziel: f.get("ziel") });
      else Object.assign(daten, { art: neueSeite.backend, start: f.get("start") || "", datenbank: !!f.get("datenbank") });
      const s = await versuche(() => api("POST", "/api/webseiten", daten), "Webseite angelegt");
      if (!s) return;
      if (s.datenbank) zeigeZugang(s);
      neuLaden();
    },
    dateien: (b) => dateiDialog("webseiten", b.dataset.name),
    www: () => dateiDialog("webseiten", ""),
    protokoll: async (b) => {
      const r = await versuche(() => api("GET", `/api/webseiten/${b.dataset.name}/protokoll`));
      if (r) oeffneDialog(`<h2>Protokoll</h2><div class="konsole"><pre>${esc(r.text)}</pre></div><div class="reihe" style="justify-content:flex-end"><button data-a="schliessen">Schließen</button></div>`);
    },
    neustart: async (b) => {
      const r = await versuche(() => api("POST", `/api/webseiten/${b.dataset.name}/neustart`, {}));
      if (r) auftrag(r.auftrag, "Neu starten", neuLaden);
    },
    zugang: (b) => zeigeZugang(seiten.find((s) => s.name === b.dataset.name)),
    bearbeiten: (b) => {
      const s = seiten.find((x) => x.name === b.dataset.name);
      oeffneDialog(`<form class="karte" style="padding:0" data-a="speichern"><h2>${esc(s.adresse)}</h2>
        ${s.art === "weiterleitung" ? `<label class="feld">Ziel im Heimnetz<input type="text" name="ziel" value="${esc(s.ziel)}" class="mono"></label>` : ""}
        ${s.start ? `<label class="feld">Startbefehl<input type="text" name="start" value="${esc(s.start)}" class="mono"></label>` : ""}
        ${s.eltern ? "" : `<label class="feld">Eigene Domains <span class="leise klein">(eine pro Zeile, z. B. meine-seite.de und www.meine-seite.de)</span>
          <textarea name="domains" rows="2" class="mono" placeholder="meine-seite.de">${esc((s.domains || []).join("\n"))}</textarea></label>
        <label class="haken"><input type="checkbox" name="umleiten" ${s.umleiten ? "checked" : ""}> Besucher immer auf die erste eigene Domain umleiten – oben im Browser steht dann nur sie, nicht ${esc(s.adresse)}</label>
        <p class="leise klein" style="margin:0">Dafür muss die Domain bei deinem Anbieter direkt auf diesen Server zeigen: ein CNAME-Eintrag auf ${esc(s.adresse)} (für www) bzw. ein A-Eintrag mit deiner öffentlichen IP – keine „Weiterleitung mit Rahmen/Maskierung“. Das HTTPS-Zertifikat holt der Server dann selbst.</p>`}
        <label class="haken"><input type="checkbox" name="https" ${s.https ? "checked" : ""}> HTTPS</label>
        <label class="haken"><input type="checkbox" name="aktiv" ${s.aktiv !== false ? "checked" : ""}> Webseite eingeschaltet</label>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="haupt" type="submit">Speichern</button></div></form>`, {
        speichern: async (form) => {
          const f = new FormData(form);
          const daten = { https: !!f.get("https"), aktiv: !!f.get("aktiv") };
          if (f.has("ziel")) daten.ziel = f.get("ziel");
          if (f.has("start")) daten.start = f.get("start");
          if (f.has("domains")) { daten.domains = f.get("domains"); daten.umleiten = !!f.get("umleiten"); }
          if (await versuche(() => api("POST", `/api/webseiten/${s.name}`, daten), "Gespeichert")) { dialog.close(); neuLaden(); }
        },
      });
    },
    loeschen: (b) => {
      const s = seiten.find((x) => x.name === b.dataset.name);
      oeffneDialog(`<h2>${esc(s.adresse)} löschen?</h2><p class="leise">Die Adresse wird aus Caddy entfernt.</p>
        ${s.art !== "weiterleitung" ? `<label class="haken"><input type="checkbox" id="dateien-weg"> Auch den Ordner mit allen Dateien löschen</label>` : ""}
        ${s.datenbank ? `<p class="leise klein">Die Datenbank ${esc(s.datenbank.name)} bleibt erhalten (unter „Datenbanken“ löschbar).</p>` : ""}
        <div class="reihe" style="justify-content:flex-end"><button data-a="schliessen">Abbrechen</button><button class="gefahr" data-a="weg">Löschen</button></div>`, {
        weg: async () => {
          const dateien = !!(document.getElementById("dateien-weg") || {}).checked;
          if (await versuche(() => api("POST", `/api/webseiten/${s.name}/loeschen`, { dateien }), "Gelöscht")) { dialog.close(); neuLaden(); }
        },
      });
    },
  });
}

function zeigeZugang(s) {
  const d = s.datenbank;
  oeffneDialog(`<h2>Datenbank-Zugang für ${esc(s.adresse)}</h2>
    <div class="felder"><div><span>Server</span><span class="mono">localhost</span></div><div><span>Datenbank</span><span class="mono">${esc(d.name)}</span></div>
    <div><span>Benutzer</span><span class="mono">${esc(d.benutzer)}</span></div><div><span>Passwort</span><span class="mono">${esc(d.passwort)}</span></div></div>
    <div class="reihe" style="justify-content:flex-end"><button class="haupt" data-a="schliessen">Fertig</button></div>`);
}

// ---------------------------------------------------------------- Dateien (Dialog)

// Adresse im Browser für eine Datei im www-Ordner: „creaos/furchi/index.html“ gehört zur Webseite
// mit dem Ordner „creaos“ → https://creaos.duckdns.org/furchi/index.html (nur Seiten, die Dateien
// selbst ausliefern: statisch und PHP)
async function webAdressen() {
  try {
    const seiten = await api("GET", "/api/webseiten");
    return Object.fromEntries((seiten || []).filter((x) => x.art !== "weiterleitung" && x.art !== "python" && x.art !== "node")
      .map((x) => [x.name, (x.https ? "https://" : "http://") + x.adresse]));
  } catch (e) { return {}; }
}
function webUrl(adressen, rel) {
  const teile = rel.split("/");
  const basis = adressen[teile[0]];
  if (!basis) return "";
  const rest = teile.slice(1).map(encodeURIComponent).join("/");
  return basis + "/" + rest;
}

async function dateiDialog(wurzel, pfad) {
  let d;
  let adressen = {};
  try {
    [d, adressen] = await Promise.all([
      api("GET", `/api/dateien/${wurzel}?pfad=${encodeURIComponent(pfad)}`),
      wurzel === "webseiten" ? webAdressen() : Promise.resolve({}),
    ]);
  } catch (e) { toast(e.message, true); return; }
  const oeffnen = (rel, ordner) => {
    const url = webUrl(adressen, rel);
    if (!url || !/^https?:\/\//.test(url)) return "";
    const ziel = url + (ordner && !url.endsWith("/") ? "/" : "");
    return `<a class="knopf" style="min-height:32px;padding:0 10px" href="${esc(ziel)}" target="_blank" rel="noopener" title="${esc(ziel)}">Im Browser</a>`;
  };
  const teile = d.pfad ? d.pfad.split("/") : [];
  const pfadZu = (i) => teile.slice(0, i + 1).join("/");
  const voll = (name) => (d.pfad ? d.pfad + "/" : "") + name;
  oeffneDialog(`<div class="titel" style="display:flex;justify-content:space-between;align-items:center;gap:12px"><h2>Dateien</h2>
      <div class="reihe"><button data-a="ordner">Neuer Ordner</button><button data-a="neu">Neue Datei</button>
      <label class="knopf haupt">Hochladen<input type="file" multiple data-a="hoch" hidden></label></div></div>
    <div class="pfad"><button data-a="gehe" data-pfad="">${wurzel === "webseiten" ? "www" : "skripte"}</button>${teile.map((t, i) => `/<button data-a="gehe" data-pfad="${esc(pfadZu(i))}">${esc(t)}</button>`).join("")}</div>
    <div class="dateiliste" style="max-height:50vh;overflow:auto">${d.eintraege.map((e) => `<div class="zeile">
      <span class="mono" style="width:18px;color:var(--text-3)">${e.ordner ? "▸" : ""}</span>
      <div class="mitte">${e.ordner ? `<button data-a="gehe" data-pfad="${esc(voll(e.name))}" style="justify-content:flex-start;border:0;background:transparent;padding:0;min-height:28px">${esc(e.name)}</button>` : `<span class="mono">${esc(e.name)}</span>`}
        <span class="leise klein">${e.ordner ? "Ordner" : groesse(e.groesse)} · ${zeit(e.geaendert)} · <span class="mono">${esc(e.modus || "")}</span></span></div>
      ${oeffnen(voll(e.name), e.ordner)}
      <button data-a="rechte" data-pfad="${esc(voll(e.name))}" data-modus="${esc(e.modus || "")}" data-ordner="${e.ordner ? 1 : ""}">Rechte</button>
      ${e.ordner ? "" : `<button data-a="bearbeite" data-pfad="${esc(voll(e.name))}">Bearbeiten</button><a class="knopf" style="min-height:32px;padding:0 10px" href="/api/dateien/${wurzel}/laden?pfad=${encodeURIComponent(voll(e.name))}">Laden</a>`}
      <button class="gefahr" data-a="weg" data-pfad="${esc(voll(e.name))}">Löschen</button></div>`).join("") || `<div class="leer">Leerer Ordner</div>`}</div>
    <div class="reihe" style="justify-content:flex-end"><button data-a="schliessen">Schließen</button></div>`, {
    gehe: (b) => dateiDialog(wurzel, b.dataset.pfad),
    ordner: () => oeffneDialog(`<form class="karte" style="padding:0" data-a="los"><h2>Neuer Ordner</h2>
        <label class="feld">Name<input type="text" name="name" required class="mono"></label>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="zurueck">Abbrechen</button><button class="haupt" type="submit">Anlegen</button></div></form>`, {
      zurueck: () => dateiDialog(wurzel, d.pfad),
      los: async (form) => {
        const name = new FormData(form).get("name").trim();
        if (await versuche(() => api("POST", `/api/dateien/${wurzel}/ordner`, { pfad: voll(name) }))) dateiDialog(wurzel, d.pfad);
      },
    }),
    neu: () => textEditor(wurzel, "", d.pfad),
    rechte: (b) => rechteDialog(wurzel, b.dataset.pfad, b.dataset.modus, !!b.dataset.ordner, d.pfad),
    bearbeite: (b) => textEditor(wurzel, b.dataset.pfad, d.pfad),
    weg: async (b) => {
      const ok = await frage("Löschen?", `„${b.dataset.pfad}“ wird endgültig gelöscht.`, "Löschen", true);
      if (ok) await versuche(() => api("POST", `/api/dateien/${wurzel}/loeschen`, { pfad: b.dataset.pfad }), "Gelöscht");
      dateiDialog(wurzel, d.pfad);
    },
    hoch: async (input) => {
      for (const datei of input.files) {
        const b64 = await dateiAlsBase64(datei);
        await versuche(() => api("POST", `/api/dateien/${wurzel}/schreiben`, { pfad: voll(datei.name), b64 }), `${datei.name} hochgeladen`);
      }
      dateiDialog(wurzel, d.pfad);
    },
  });
}

// Rechte wie bei FTP-Programmen: drei Ziffern (Besitzer, Gruppe, Alle), je 4 = lesen, 2 = schreiben, 1 = ausführen
function rechteText(m) {
  const teil = (z) => ["lesen", "schreiben", "ausführen"].filter((_, i) => z & (4 >> i)).join(", ") || "nichts";
  if (!/^[0-7]{3}$/.test(m)) return "";
  return `Besitzer: ${teil(+m[0])} · Gruppe: ${teil(+m[1])} · Alle: ${teil(+m[2])}`;
}

function rechteDialog(wurzel, pfad, modus, ordner, zurueck) {
  oeffneDialog(`<form class="karte" style="padding:0" data-a="los"><h2>Rechte für ${esc(pfad)}</h2>
      <label class="feld">Rechte (z. B. 644, 755, 777)<input type="text" name="modus" value="${esc(modus)}" required pattern="0?[0-7]{3}" inputmode="numeric" maxlength="4" class="mono"></label>
      <div class="chips">${["664", "775", "644", "755", "777"].map((m) => `<button type="button" data-a="wahl" data-wert="${m}">${m}</button>`).join("")}</div>
      <div class="leise klein" id="rechte-text">${esc(rechteText(modus))}</div>
      ${ordner ? `<label class="haken"><input type="checkbox" name="rekursiv"> Auch für alle Dateien und Ordner darin</label>` : ""}
      <p class="leise klein">${wurzel === "webseiten"
        ? "Im www-Ordner üblich: 664 für HTML-, PHP- und Bilddateien, 775 für Ordner – dann kannst du sie auch per FTP und im Dateibrowser bearbeiten. 644/755 heißt: nur noch lesen. 777 erlaubt allen alles – nur nutzen, wenn ein Programm darin schreiben muss."
        : "Üblich: 644 für Dateien, 755 für Ordner und ausführbare Skripte. 777 erlaubt allen alles – nur nutzen, wenn ein Programm darin schreiben muss."}</p>
      <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="zurueck">Abbrechen</button><button class="haupt" type="submit">Übernehmen</button></div></form>`, {
    zurueck: () => dateiDialog(wurzel, zurueck),
    wahl: (b) => { const f = dialogInhalt.querySelector("input[name=modus]"); f.value = b.dataset.wert; document.getElementById("rechte-text").textContent = rechteText(f.value); },
    los: async (form) => {
      const fd = new FormData(form);
      if (await versuche(() => api("POST", `/api/dateien/${wurzel}/rechte`, { pfad, modus: fd.get("modus").trim(), rekursiv: !!fd.get("rekursiv") }), "Rechte gesetzt")) dateiDialog(wurzel, zurueck);
    },
  });
  const feld = dialogInhalt.querySelector("input[name=modus]");
  feld.addEventListener("input", () => { document.getElementById("rechte-text").textContent = rechteText(feld.value.replace(/^0(?=\d{3}$)/, "")); });
}

function dateiAlsBase64(datei) {
  return new Promise((ok, fehler) => {
    const r = new FileReader();
    r.onload = () => ok(String(r.result).split(",", 2)[1] || "");
    r.onerror = () => fehler(r.error);
    r.readAsDataURL(datei);
  });
}

async function textEditor(wurzel, pfad, zurueck) {
  let text = "";
  if (pfad) {
    const r = await versuche(() => api("GET", `/api/dateien/${wurzel}/text?pfad=${encodeURIComponent(pfad)}`));
    if (!r) return;
    text = r.text;
  }
  oeffneDialog(`<h2>${pfad ? esc(pfad) : "Neue Datei"}</h2>
    ${pfad ? "" : `<label class="feld">Dateiname<input type="text" id="ed-name" placeholder="index.html" class="mono"></label>`}
    <textarea id="ed-text" spellcheck="false" style="min-height:50vh">${esc(text)}</textarea>
    <div class="reihe" style="justify-content:flex-end"><button data-a="zurueck">Zurück</button><button class="haupt" data-a="speichern">Speichern</button></div>`, {
    zurueck: () => dateiDialog(wurzel, zurueck),
    speichern: async () => {
      const ziel = pfad || ((zurueck ? zurueck + "/" : "") + document.getElementById("ed-name").value.trim());
      if (await versuche(() => api("POST", `/api/dateien/${wurzel}/schreiben`, { pfad: ziel, text: document.getElementById("ed-text").value }), "Gespeichert")) dateiDialog(wurzel, zurueck);
    },
  });
}

// ---------------------------------------------------------------- Skripte

let skriptAuswahl = null;
const TAGE = [["mo", "Montag"], ["di", "Dienstag"], ["mi", "Mittwoch"], ["do", "Donnerstag"], ["fr", "Freitag"], ["sa", "Samstag"], ["so", "Sonntag"]];
const PLAENE = [["manuell", "Manuell"], ["5min", "Alle 5 Min."], ["stuendlich", "Stündlich"], ["taeglich", "Täglich"], ["woechentlich", "Wöchentlich"]];
const KURZ = { Bash: "sh", Python: "py", "Node.js": "js", PHP: "php" };

function planText(s) {
  if (s.plan === "manuell") return "nur von Hand";
  if (s.plan === "5min") return "alle 5 Minuten";
  if (s.plan === "stuendlich") return "stündlich";
  if (s.plan === "taeglich") return "täglich um " + s.uhrzeit;
  return "jeden " + (TAGE.find((t) => t[0] === s.tag) || ["", "Montag"])[1] + " um " + s.uhrzeit;
}

async function skripteAnsicht(el, nr) {
  let liste;
  try { liste = await api("GET", "/api/skripte"); } catch (e) { el.innerHTML = `<div class="leer">${esc(e.message)}</div>`; return; }
  if (!aktuell(nr)) return;
  if (skriptAuswahl !== "neu" && !liste.find((s) => s.name === skriptAuswahl)) skriptAuswahl = liste.length ? liste[0].name : "neu";
  const s = liste.find((x) => x.name === skriptAuswahl) || { name: "", datei: "", plan: "manuell", uhrzeit: "03:00", tag: "mo" };
  const neu = skriptAuswahl === "neu";
  let inhalt = "";
  if (!neu) {
    const r = await versuche(() => api("GET", "/api/skripte/" + s.name));
    inhalt = r ? r.inhalt : "";
  }
  if (!aktuell(nr)) return;
  const entwurf = { plan: s.plan, uhrzeit: s.uhrzeit, tag: s.tag };
  el.innerHTML = `
    <div class="kopf"><div><h1>Skripte</h1><div class="unter">Hochladen, starten und zeitgesteuert ausführen lassen.</div></div>
      <div class="reihe"><label class="knopf gross">Skript hochladen<input type="file" accept=".sh,.py,.js,.php" data-a="hoch" hidden></label>
      <button class="haupt gross" data-a="neu">Neues Skript</button></div></div>
    <div class="spalten">
      <section class="karte seite" style="padding:10px;gap:4px;max-width:420px;flex-basis:340px">
        ${liste.map((x) => `<button class="liste-knopf" data-a="waehle" data-name="${x.name}" aria-current="${x.name === skriptAuswahl}"><span>
          <span class="symbol" style="width:36px;height:36px;font-size:12px">${KURZ[x.sprache] || "?"}</span>
          <span class="mitte"><span class="mono" style="font-size:14px">${esc(x.datei)}</span><span class="leise klein">${esc(planText(x))}</span></span>
          ${ergebnisMarke(x.ergebnis)}</span></button>`).join("") || `<div class="leer">Noch keine Skripte.</div>`}
      </section>
      <div class="haupt">
        <section class="karte hell">
          <div class="reihe"><input type="text" id="sk-datei" value="${esc(s.datei)}" placeholder="backup.sh" class="mono" aria-label="Dateiname" style="flex:1 1 220px;width:auto">
            ${neu ? "" : `<button data-a="starten">Jetzt starten</button><button class="gefahr" data-a="loeschen">Löschen</button>`}
            <button class="haupt" data-a="speichern">Speichern</button></div>
          <div class="feld"><span class="leise klein">Zeitplan</span><div class="reihe">
            <div class="chips" id="sk-plaene">${PLAENE.map(([id, n]) => `<button data-a="plan" data-wert="${id}" aria-pressed="${entwurf.plan === id}">${n}</button>`).join("")}</div>
            <span id="sk-zeit" class="reihe" ${entwurf.plan === "taeglich" || entwurf.plan === "woechentlich" ? "" : "hidden"}>
              <select id="sk-tag" aria-label="Wochentag" style="width:auto" ${entwurf.plan === "woechentlich" ? "" : "hidden"}>${TAGE.map(([id, n]) => `<option value="${id}" ${entwurf.tag === id ? "selected" : ""}>${n}</option>`).join("")}</select>
              <label class="reihe klein">um <input type="time" id="sk-uhr" value="${esc(entwurf.uhrzeit)}" style="width:auto"></label></span></div></div>
          ${neu ? "" : `<div class="felder"><div><span>Sprache</span><span>${esc(s.sprache)}</span></div><div><span>Letzter Lauf</span><span>${zeit(s.zuletzt)}</span></div>
            <div><span>Nächster Lauf</span><span>${s.naechster ? zeit(s.naechster) : "–"}</span></div><div><span>Ergebnis</span><span>${ergebnisMarke(s.ergebnis)}</span></div></div>`}
        </section>
        <section class="konsole"><div class="titel">Skript<span class="leise klein">Läuft als Administrator</span></div>
          <textarea id="sk-text" spellcheck="false" style="min-height:300px">${esc(inhalt)}</textarea></section>
        ${neu ? "" : `<section class="konsole"><div class="titel">Protokoll<button data-a="protokoll">Aktualisieren</button></div><pre id="sk-log">…</pre></section>`}
      </div>
    </div>`;
  const ladeLog = async () => {
    const r = await versuche(() => api("GET", `/api/skripte/${s.name}/protokoll`));
    const log = document.getElementById("sk-log");
    if (r && log) { log.textContent = r.text; log.scrollTop = log.scrollHeight; }
  };
  const neuLaden = () => { if (aktuell(nr)) skripteAnsicht(el, nr); };
  binde(el, {
    waehle: (b) => { skriptAuswahl = b.dataset.name; neuLaden(); },
    neu: () => { skriptAuswahl = "neu"; neuLaden(); },
    plan: (b) => {
      entwurf.plan = b.dataset.wert;
      el.querySelectorAll("#sk-plaene button").forEach((x) => x.setAttribute("aria-pressed", x === b));
      document.getElementById("sk-zeit").hidden = !(entwurf.plan === "taeglich" || entwurf.plan === "woechentlich");
      document.getElementById("sk-tag").hidden = entwurf.plan !== "woechentlich";
    },
    hoch: async (input) => {
      const datei = input.files[0];
      if (!datei) return;
      skriptAuswahl = "neu";
      await skripteAnsicht(el, nr);
      document.getElementById("sk-datei").value = datei.name;
      document.getElementById("sk-text").value = await datei.text();
      toast("Geladen – jetzt Zeitplan wählen und speichern.");
    },
    speichern: async () => {
      const daten = { datei: document.getElementById("sk-datei").value.trim(), plan: entwurf.plan,
        uhrzeit: document.getElementById("sk-uhr").value || "03:00", tag: document.getElementById("sk-tag").value,
        inhalt: document.getElementById("sk-text").value };
      if (!neu) daten.name = s.name;
      const r = await versuche(() => api("POST", "/api/skripte", daten), "Gespeichert");
      if (r) { skriptAuswahl = r.name; neuLaden(); }
    },
    starten: async () => {
      const r = await versuche(() => api("POST", `/api/skripte/${s.name}/starten`, {}), "Gestartet");
      if (r) setTimeout(() => { ladeLog(); }, 1500);
    },
    loeschen: async () => {
      if (!(await frage("Skript löschen?", `${s.datei} und sein Zeitplan werden entfernt.`, "Löschen", true))) return;
      if (await versuche(() => api("POST", `/api/skripte/${s.name}/loeschen`, {}), "Gelöscht")) { skriptAuswahl = null; neuLaden(); }
    },
    protokoll: ladeLog,
  });
  if (!neu) ladeLog();
}

// ---------------------------------------------------------------- Datenbanken

const dbZustand = { db: null, tabelle: null, reiter: "daten", seite: 0, sql: "" };

// ---------------------------------------------------------------- Freigaben

const RECHTE_TEXT = { "": "Kein Zugriff", lesen: "Nur lesen", schreiben: "Lesen und schreiben" };

async function freigabenAnsicht(el, nr) {
  let d;
  try { d = await api("GET", "/api/freigaben"); } catch (e) { el.innerHTML = `<div class="leer">${esc(e.message)}</div>`; return; }
  if (!aktuell(nr)) return;
  const host = (zustand.hostname || "gibeon-server") + ".local";
  el.innerHTML = `
    <div class="kopf"><div><h1>Freigaben</h1><div class="unter reihe">${(d.freigaben.length || Object.keys((d.www || {}).rechte || {}).length)
        ? `<span class="punkt ${d.aktiv ? "gut" : "warn"}"></span>${d.aktiv ? "Im Heimnetz erreichbar unter" : "Dateifreigabe startet gerade …"} <span class="mono">smb://${esc(host)}</span>`
        : "Ordner im Heimnetz teilen – Gibeon OS zeigt sie im Dateibrowser links unter den Laufwerken."}</div></div>
      <div class="reihe"><button class="gross" data-a="benutzerneu">Benutzer anlegen</button>
        <button class="haupt gross" data-a="neu" ${d.benutzer.length ? "" : "disabled title=\"Erst einen Benutzer anlegen\""}>Neue Freigabe</button></div></div>
    ${d.benutzer.length ? "" : `<div class="hinweis">Leg zuerst einen Benutzer an. Mit seinem Namen und Passwort meldet sich Gibeon OS
      (Systemsteuerung › Gibeon Server) an den Freigaben an. Diese Benutzer können sich nicht am Server selbst anmelden.</div>`}
    <div class="spalten">
      <div class="haupt">
        ${d.benutzer.length ? `<section class="karte hell">
          <div><b class="mono">www</b> <span class="marke-klein">Webseiten</span>
            <div class="leise klein">Der Ordner mit allen Homepages – im Dateibrowser von Gibeon OS als „www“ · <span class="mono">smb://${esc(host)}/www</span></div></div>
          <div class="felder">${d.benutzer.map((b) => `<div><span class="mono">${esc(b)}</span><span>
            <select data-a="recht" data-freigabe="www" data-benutzer="${esc(b)}" aria-label="Rechte von ${esc(b)} auf www" style="width:auto">
              ${Object.entries(RECHTE_TEXT).map(([k, n]) => `<option value="${k}" ${(((d.www || {}).rechte || {})[b] || "") === k ? "selected" : ""}>${n}</option>`).join("")}
            </select></span></div>`).join("")}</div>
        </section>` : ""}
        ${d.freigaben.map((f) => `<section class="karte hell">
          <div class="reihe" style="justify-content:space-between"><div><b class="mono">${esc(f.name)}</b>
            <div class="leise klein">${esc(f.beschreibung || "")}${f.beschreibung ? " · " : ""}<span class="mono">smb://${esc(host)}/${esc(f.name)}</span></div></div>
            <button class="gefahr" data-a="weg" data-name="${esc(f.name)}">Löschen</button></div>
          <div class="felder">${d.benutzer.map((b) => `<div><span class="mono">${esc(b)}</span><span>
            <select data-a="recht" data-freigabe="${esc(f.name)}" data-benutzer="${esc(b)}" aria-label="Rechte von ${esc(b)} auf ${esc(f.name)}" style="width:auto">
              ${Object.entries(RECHTE_TEXT).map(([k, n]) => `<option value="${k}" ${((f.rechte || {})[b] || "") === k ? "selected" : ""}>${n}</option>`).join("")}
            </select></span></div>`).join("")}</div>
        </section>`).join("") || `<section class="karte"><div class="leer">Noch keine Freigabe.</div></section>`}
      </div>
      <aside class="karte seite" style="padding:16px;gap:6px;max-width:340px">
        <div class="ueberschrift-klein">Benutzer der Freigaben</div>
        ${d.benutzer.length ? `<div class="leise klein" style="padding:0 8px 6px">Mit diesem Namen und Passwort meldest du dich in Gibeon OS an:
          Systemsteuerung › Gibeon Server, Adresse <span class="mono">${esc(location.hostname || "gibeon-server.local")}</span>.</div>` : ""}
        ${d.benutzer.map((b) => `<div style="padding:8px;border-top:1px solid var(--linie)">
          <div class="reihe klein" style="justify-content:space-between"><span><span class="leise">Benutzername</span><br><span class="mono">${esc(b)}</span></span>
            <button class="gefahr" data-a="benutzerweg" data-name="${esc(b)}">Löschen</button></div>
          <div class="reihe klein" style="justify-content:space-between;margin-top:6px"><span><span class="leise">Passwort</span><br>
            <span class="mono" data-pw="${esc(b)}">••••••••</span></span>
            <span class="reihe"><button data-a="zeigen" data-name="${esc(b)}">Anzeigen</button><button data-a="passwort" data-name="${esc(b)}">Ändern</button></span></div>
        </div>`).join("")
          || `<div class="leise klein" style="padding:6px 8px">Noch keine Benutzer.</div>`}
      </aside>
    </div>`;
  const neuLaden = () => { if (aktuell(nr)) freigabenAnsicht(el, nr); };
  const benutzerDialog = (name) => {
    const titel = name ? "Neues Passwort" : "Benutzer anlegen";
    const namensFeld = name ? "" : '<label class="feld">Benutzername (Kleinbuchstaben, Ziffern, -)<input type="text" name="name" required pattern="[a-z][a-z0-9-]{0,31}" class="mono" autocomplete="off"></label>';
    oeffneDialog(`<form class="karte" style="padding:0" data-a="speichern"><h2>${titel}</h2>${namensFeld}
      <label class="feld">Passwort (mindestens 8 Zeichen)<input type="password" name="passwort" required minlength="8" autocomplete="new-password"></label>
      <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="haupt" type="submit">Speichern</button></div></form>`, {
      speichern: async (form) => {
        const f = new FormData(form);
        const daten = { name: name || f.get("name"), passwort: f.get("passwort") };
        if (await versuche(() => api("POST", "/api/freigaben/benutzer", daten), "Gespeichert")) {
          dialog.close(); neuLaden();
        }
      },
    });
  };
  binde(el, {
    benutzerneu: () => benutzerDialog(""),
    passwort: (b) => benutzerDialog(b.dataset.name),
    zeigen: async (b) => {
      const feld = el.querySelector(`[data-pw="${CSS.escape(b.dataset.name)}"]`);
      if (!feld) return;
      if (b.dataset.offen) { feld.textContent = "••••••••"; b.textContent = "Anzeigen"; delete b.dataset.offen; return; }
      try {
        const r = await api("GET", "/api/freigaben/benutzer/" + b.dataset.name + "/passwort");
        if (r.passwort == null) { toast("Unbekannt – das Passwort wurde vor diesem Update gesetzt. Über „Ändern“ neu festlegen."); return; }
        feld.textContent = r.passwort; b.textContent = "Verbergen"; b.dataset.offen = "1";
      } catch (e) { toast(e.message, true); }
    },
    benutzerweg: async (b) => {
      const frageText = "Er kann danach keine Freigabe mehr öffnen. Die Dateien bleiben erhalten.";
      if (!(await frage("Diesen Benutzer löschen?", frageText, "Löschen", true))) return;
      const pfad = "/api/freigaben/benutzer/" + b.dataset.name + "/loeschen";
      if (await versuche(() => api("POST", pfad, {}), "Gelöscht")) neuLaden();
    },
    neu: () => oeffneDialog(`<form class="karte" style="padding:0" data-a="anlegen"><h2>Neue Freigabe</h2>
        <label class="feld">Name (Kleinbuchstaben, Ziffern, -)<input type="text" name="name" required pattern="[a-z0-9][a-z0-9-]{0,39}" class="mono" autocomplete="off"></label>
        <label class="feld">Beschreibung (freiwillig)<input type="text" name="beschreibung" maxlength="120"></label>
        <div class="feld"><span class="leise klein">Wer darf hinein?</span><div class="felder">${d.benutzer.map((b) => `<div><span class="mono">${esc(b)}</span><span>
          <select name="recht-${esc(b)}" style="width:auto">${Object.entries(RECHTE_TEXT).map(([k, n]) => `<option value="${k}" ${k === "schreiben" ? "selected" : ""}>${n}</option>`).join("")}</select></span></div>`).join("")}</div></div>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="haupt" type="submit">Anlegen</button></div></form>`, {
      anlegen: async (form) => {
        const f = new FormData(form), rechte = {};
        d.benutzer.forEach((b) => { const r = f.get("recht-" + b); if (r) rechte[b] = r; });
        if (await versuche(() => api("POST", "/api/freigaben", { name: f.get("name"), beschreibung: f.get("beschreibung"), rechte }), "Freigabe angelegt")) {
          dialog.close(); neuLaden();
        }
      },
    }),
    recht: async (sel) => {
      const f = sel.dataset.freigabe === "www" ? (d.www = { name: "www", rechte: {}, ...(d.www || {}) })
        : d.freigaben.find((x) => x.name === sel.dataset.freigabe);
      const rechte = { ...(f.rechte || {}) };
      if (sel.value) rechte[sel.dataset.benutzer] = sel.value; else delete rechte[sel.dataset.benutzer];
      if (await versuche(() => api("POST", `/api/freigaben/${f.name}`, { rechte }), "Rechte gespeichert")) f.rechte = rechte;
    },
    weg: (b) => oeffneDialog(`<form class="karte" style="padding:0" data-a="loeschen"><h2>Freigabe ${esc(b.dataset.name)} löschen?</h2>
        <p class="leise">Ohne Haken bleiben die Dateien auf dem Server und tauchen wieder auf, wenn du eine Freigabe mit gleichem Namen anlegst.</p>
        <label class="haken"><input type="checkbox" name="dateien"> Auch alle Dateien darin löschen</label>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="gefahr" type="submit">Löschen</button></div></form>`, {
      loeschen: async (form) => {
        if (await versuche(() => api("POST", `/api/freigaben/${b.dataset.name}/loeschen`, { dateien: !!new FormData(form).get("dateien") }), "Gelöscht")) {
          dialog.close(); neuLaden();
        }
      },
    }),
  });
}

async function datenbankenAnsicht(el, nr) {
  let d;
  try { d = await api("GET", "/api/db"); } catch (e) { el.innerHTML = `<div class="leer">${esc(e.message)}</div>`; return; }
  if (!aktuell(nr)) return;
  if (!d.status.laeuft) {
    el.innerHTML = `<div class="kopf"><h1>Datenbanken</h1></div><div class="hinweis warn">MariaDB läuft gerade nicht. Unter System › Systemprotokoll steht, warum.</div>`;
    return;
  }
  if (dbZustand.db && !d.datenbanken.find((x) => x.name === dbZustand.db)) { dbZustand.db = null; dbZustand.tabelle = null; }
  if (!dbZustand.db && d.datenbanken.length) dbZustand.db = d.datenbanken[0].name;
  let tabellen = [];
  if (dbZustand.db) tabellen = (await versuche(() => api("GET", `/api/db/${dbZustand.db}/tabellen`))) || [];
  if (!aktuell(nr)) return;
  if (dbZustand.tabelle && !tabellen.find((t) => t.name === dbZustand.tabelle)) dbZustand.tabelle = null;
  if (!dbZustand.tabelle && tabellen.length) dbZustand.tabelle = tabellen[0].name;
  const reiter = [["daten", "Daten"], ["struktur", "Struktur"], ["sql", "SQL"], ["benutzer", "Benutzer"]];
  el.innerHTML = `
    <div class="kopf"><div><h1>Datenbanken</h1><div class="unter reihe"><span class="punkt gut"></span>${esc(((d.status.version.match(/(\d+\.\d+\.\d+)-MariaDB/) || [])[1] ? "MariaDB " + d.status.version.match(/(\d+\.\d+\.\d+)-MariaDB/)[1] : "MariaDB") + " läuft")}</div></div>
      <div class="reihe">${dbZustand.db ? `<label class="knopf gross">Importieren<input type="file" accept=".sql" data-a="import" hidden></label>
        <a class="knopf gross" href="/api/db/${esc(dbZustand.db)}/export">Exportieren</a>` : ""}
        <button class="haupt gross" data-a="neuedb">Neue Datenbank</button></div></div>
    <div class="spalten">
      <aside class="karte seite" style="padding:16px;gap:6px">
        <div class="ueberschrift-klein">Datenbanken</div>
        ${d.datenbanken.map((x) => `<div><button class="liste-knopf" style="min-height:40px" data-a="db" data-name="${x.name}" aria-current="${x.name === dbZustand.db}"><span>
            <span class="mitte"><span class="mono">${esc(x.name)}</span></span><span class="leise klein">${groesse(x.groesse)}</span></span></button>
          ${x.name === dbZustand.db && tabellen.length ? `<div class="baum">${tabellen.map((t) => `<button data-a="tabelle" data-name="${t.name}" aria-current="${t.name === dbZustand.tabelle}">${esc(t.name)}</button>`).join("")}</div>` : ""}
          </div>`).join("") || `<div class="leer">Noch keine Datenbank.</div>`}
        <div style="height:1px;background:var(--linie);margin:6px 0"></div>
        <div class="ueberschrift-klein">Benutzer</div>
        ${d.benutzer.map((u) => `<div class="reihe klein" style="padding:6px 8px;justify-content:space-between"><span class="mono">${esc(u.name)}</span>
          <span class="leise">${esc(rechteText(u.rechte))}</span></div>`).join("") || `<div class="leise klein" style="padding:6px 8px">Keine eigenen Benutzer.</div>`}
      </aside>
      <div class="haupt">
        <div class="segment" style="align-self:flex-start">${reiter.map(([id, n]) => `<button data-a="reiter" data-wert="${id}" aria-pressed="${dbZustand.reiter === id}">${n}</button>`).join("")}</div>
        <div id="db-feld"><div class="leer">Wird geladen …</div></div>
        ${dbZustand.db ? `<div class="reihe" style="justify-content:flex-end"><button class="gefahr" data-a="dbweg">Datenbank ${esc(dbZustand.db)} löschen</button></div>` : ""}
      </div>
    </div>`;
  const neuLaden = () => { if (aktuell(nr)) datenbankenAnsicht(el, nr); };
  binde(el, {
    db: (b) => { dbZustand.db = b.dataset.name; dbZustand.tabelle = null; dbZustand.seite = 0; neuLaden(); },
    tabelle: (b) => { dbZustand.tabelle = b.dataset.name; dbZustand.seite = 0; if (dbZustand.reiter !== "struktur") dbZustand.reiter = "daten"; neuLaden(); },
    reiter: (b) => { dbZustand.reiter = b.dataset.wert; neuLaden(); },
    neuedb: () => oeffneDialog(`<form class="karte" style="padding:0" data-a="anlegen"><h2>Neue Datenbank</h2>
        <label class="feld">Name (Buchstaben, Ziffern, _)<input type="text" name="name" required pattern="[A-Za-z0-9_]{1,64}" class="mono"></label>
        <label class="haken"><input type="checkbox" name="benutzer" checked> Gleichnamigen Benutzer mit allen Rechten anlegen</label>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="haupt" type="submit">Anlegen</button></div></form>`, {
      anlegen: async (form) => {
        const f = new FormData(form), name = f.get("name");
        if (!(await versuche(() => api("POST", "/api/db", { name })))) return;
        dbZustand.db = name; dbZustand.tabelle = null;
        if (f.get("benutzer")) {
          const r = await versuche(() => api("POST", "/api/db/benutzer", { name, db: name, rechte: "alle" }));
          if (r) { zeigeZugang({ adresse: name, datenbank: { name, benutzer: name, passwort: r.passwort } }); neuLaden(); return; }
        }
        dialog.close(); toast("Datenbank angelegt"); neuLaden();
      },
    }),
    dbweg: () => oeffneDialog(`<form class="karte" style="padding:0" data-a="weg"><h2>Datenbank ${esc(dbZustand.db)} löschen?</h2>
        <p class="leise">Alle Tabellen und Daten darin sind danach weg. Tippe zur Bestätigung den Namen ein.</p>
        <input type="text" name="bestaetigung" class="mono" aria-label="Name zur Bestätigung" required>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="gefahr" type="submit">Endgültig löschen</button></div></form>`, {
      weg: async (form) => {
        if (await versuche(() => api("POST", `/api/db/${dbZustand.db}/loeschen`, { bestaetigung: new FormData(form).get("bestaetigung") }), "Gelöscht")) {
          dialog.close(); dbZustand.db = null; neuLaden();
        }
      },
    }),
    import: async (input) => {
      const datei = input.files[0];
      if (!datei) return;
      toast("Import läuft …");
      if (await versuche(async () => api("POST", `/api/db/${dbZustand.db}/import`, { daten: await dateiAlsBase64(datei) }), "Import fertig")) neuLaden();
    },
  });
  const feld = document.getElementById("db-feld");
  if (dbZustand.reiter === "benutzer") return dbBenutzer(feld, d, neuLaden);
  if (dbZustand.reiter === "sql") return dbSql(feld);
  if (!dbZustand.tabelle) { feld.innerHTML = `<div class="karte"><div class="leer">Diese Datenbank hat noch keine Tabellen. Lege sie im Reiter „SQL“ an.</div></div>`; return; }
  if (dbZustand.reiter === "struktur") {
    const r = await versuche(() => api("GET", `/api/db/${dbZustand.db}/${dbZustand.tabelle}/struktur`));
    if (r && aktuell(nr)) feld.innerHTML = tabelleHtml(r.spalten, r.zeilen);
    return;
  }
  const r = await versuche(() => api("GET", `/api/db/${dbZustand.db}/${dbZustand.tabelle}/daten?seite=${dbZustand.seite}`));
  if (!r || !aktuell(nr)) return;
  const seiten = Math.max(1, Math.ceil(r.gesamt / r.pro_seite));
  feld.innerHTML = tabelleHtml(r.spalten, r.zeilen) + `<div class="reihe" style="justify-content:space-between;margin-top:10px">
    <span class="leise klein">${r.gesamt.toLocaleString("de-DE")} Zeilen · Tabelle ${esc(dbZustand.tabelle)}</span>
    <span class="reihe"><button data-a="zurueck" ${r.seite === 0 ? "disabled" : ""}>Zurück</button><span class="klein">Seite ${r.seite + 1} von ${seiten}</span>
    <button data-a="weiter" ${r.seite + 1 >= seiten ? "disabled" : ""}>Weiter</button></span></div>`;
  binde(feld, {
    zurueck: () => { dbZustand.seite--; neuLaden(); },
    weiter: () => { dbZustand.seite++; neuLaden(); },
  });
}

function rechteText(rechte) {
  if (!rechte.length) return "keine Rechte";
  const r = rechte[0];
  const db = (r.match(/ON `([^`]+)`/) || [])[1] || "alle";
  return (r.includes("ALL PRIVILEGES") ? "alle Rechte" : r.includes("INSERT") ? "schreiben" : "lesen") + " · " + db;
}

function tabelleHtml(spalten, zeilen) {
  if (!spalten.length) return `<div class="karte"><div class="leer">Keine Ergebnisse.</div></div>`;
  return `<div class="tabelle"><table><thead><tr>${spalten.map((s) => `<th>${esc(s)}</th>`).join("")}</tr></thead>
    <tbody>${zeilen.map((z) => `<tr>${z.map((v) => v === null ? `<td class="null">NULL</td>` : `<td title="${esc(v)}">${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

function dbSql(feld) {
  feld.innerHTML = `<section class="konsole"><div class="titel">SQL-Editor${dbZustand.db ? ` · <span class="mono">${esc(dbZustand.db)}</span>` : ""}
      <button class="haupt" data-a="los">Ausführen</button></div>
    <textarea id="sql-text" spellcheck="false" placeholder="SELECT * FROM tabelle LIMIT 10;">${esc(dbZustand.sql)}</textarea></section>
    <div id="sql-ergebnis" style="margin-top:16px"></div>`;
  const text = document.getElementById("sql-text");
  const los = async () => {
    dbZustand.sql = text.value;
    const r = await versuche(() => api("POST", "/api/db/sql", { db: dbZustand.db, sql: text.value }));
    if (!r) return;
    document.getElementById("sql-ergebnis").innerHTML = r.spalten.length
      ? tabelleHtml(r.spalten, r.zeilen) + (r.gekuerzt ? `<p class="leise klein">Nur die ersten 500 Zeilen.</p>` : "")
      : `<div class="hinweis">Ausgeführt. Betroffene Zeilen: ${r.betroffen}</div>`;
  };
  text.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); los(); } });
  binde(feld, { los });
}

function dbBenutzer(feld, d, neuLaden) {
  feld.innerHTML = `<div class="raster" style="--min:320px">
    <section class="karte"><h2>Benutzer</h2><div>${d.benutzer.map((u) => `<div class="zeile"><div class="mitte"><span class="mono">${esc(u.name)}@${esc(u.host)}</span>
      <span class="leise klein">${esc(rechteText(u.rechte))}</span></div><button class="gefahr" data-a="weg" data-name="${esc(u.name)}" data-host="${esc(u.host)}">Löschen</button></div>`).join("") || `<div class="leer">Keine eigenen Benutzer.</div>`}</div></section>
    <form class="karte hell" data-a="anlegen"><h2>Neuer Benutzer</h2>
      <label class="feld">Name<input type="text" name="name" required pattern="[A-Za-z0-9_]{1,64}" class="mono"></label>
      <label class="feld">Passwort (leer lassen = zufällig)<input type="text" name="passwort" class="mono" autocomplete="off"></label>
      <label class="feld">Datenbank<select name="db"><option value="">– keine –</option>${d.datenbanken.map((x) => `<option ${x.name === dbZustand.db ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select></label>
      <label class="feld">Rechte<select name="rechte"><option value="alle">Alle Rechte</option><option value="schreiben">Lesen und schreiben</option><option value="lesen">Nur lesen</option></select></label>
      <button class="haupt gross" type="submit">Anlegen</button></form></div>`;
  binde(feld, {
    anlegen: async (form) => {
      const f = Object.fromEntries(new FormData(form));
      const r = await versuche(() => api("POST", "/api/db/benutzer", f));
      if (r) { zeigeZugang({ adresse: f.name, datenbank: { name: f.db || "–", benutzer: f.name, passwort: r.passwort } }); neuLaden(); }
    },
    weg: async (b) => {
      if (!(await frage("Benutzer löschen?", `${b.dataset.name} kann sich danach nicht mehr anmelden.`, "Löschen", true))) return;
      if (await versuche(() => api("POST", `/api/db/benutzer/${b.dataset.name}/loeschen`, { host: b.dataset.host }), "Gelöscht")) neuLaden();
    },
  });
}

// ---------------------------------------------------------------- System

async function systemAnsicht(el, nr) {
  let d;
  try { d = await api("GET", "/api/system"); } catch (e) { el.innerHTML = `<div class="leer">${esc(e.message)}</div>`; return; }
  if (!aktuell(nr)) return;
  const g = d.geraet, u = d.updates, s = d.sicherheit;
  const letzte = d.neuerungen[0] || { neu: [], verbessert: [], behoben: [] };
  const punkte = [...(letzte.neu || []), ...(letzte.verbessert || []), ...(letzte.behoben || [])];
  el.innerHTML = `
    <div class="kopf"><div><h1>System</h1><div class="unter">Updates, Netzwerk, Sicherheit und Werkzeuge.</div></div>
      <div class="reihe"><button class="gross" data-a="energie" data-wert="reboot">Neu starten</button><button class="gefahr gross" data-a="energie" data-wert="poweroff">Herunterfahren</button></div></div>
    ${u.neustart_noetig ? `<div class="hinweis reihe" style="justify-content:space-between">Ein Update ist geladen und wird beim nächsten Neustart aktiv.<button class="haupt" data-a="energie" data-wert="reboot">Jetzt neu starten</button></div>` : ""}
    <div class="raster" style="--min:440px">
      <section class="karte hell">
        <div class="titel"><h2>Updates</h2><div class="segment">
          <button data-a="kanal" data-wert="test" aria-pressed="${u.kanal === "test"}">Testkanal</button>
          <button data-a="kanal" data-wert="stabil" aria-pressed="${u.kanal === "stabil"}">Stabil</button></div></div>
        <div class="felder"><div><span>Installiert</span><span>${esc(g.version || g.system)}</span></div><div><span>Kanal</span><span>${u.kanal === "test" ? "Testkanal" : "Stabil"}</span></div>
          <div><span>Zusätzlich installiert</span><span class="mono">${esc((u.zusatzpakete || []).join(", ") || "–")}</span></div></div>
        <div class="reihe"><button data-a="pruefen">Nach Updates suchen</button><button class="haupt" data-a="installieren">Update installieren</button></div>
        <div class="zeile"><div class="mitte"><span>Nachts automatisch neu starten</span>
          <span class="leise klein">Updates werden täglich im Hintergrund geladen. Liegt eins bereit, startet der Server um 4:30 Uhr kurz neu.</span></div>
          <button class="schalter" aria-label="Nachts automatisch neu starten" aria-pressed="${u.auto_neustart}" data-a="autoneustart"></button></div>
        <div class="feld"><span class="leise klein">Neuerungen ansehen · ${esc(letzte.titel || "")}</span>
          <ul class="neu">${punkte.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>
          ${d.neuerungen.length > 1 ? `<button data-a="alleneuerungen" style="align-self:flex-start">Alle Neuerungen</button>` : ""}</div>
      </section>
      <section class="karte">
        <div class="titel"><h2>Gerät und Netzwerk</h2><button data-a="hostname">Namen ändern</button></div>
        <div class="felder" style="grid-template-columns:repeat(2,minmax(0,1fr))">
          <div><span>Gerät</span><span>${esc(g.modell || "–")}</span></div><div><span>Prozessor</span><span>${esc(g.prozessor || "–")}</span></div>
          <div><span>Arbeitsspeicher</span><span>${groesse(g.ram)}</span></div>
          <div><span>Datenträger</span><span>${g.platten.map((p) => `${esc(p.groesse)} ${p.ssd ? "SSD" : "Festplatte"}`).join(", ") || "–"}</span></div>
          <div><span>Name im Netzwerk</span><span class="mono">${esc(g.hostname)}.local</span></div>
          <div><span>Adresse</span><span class="mono">${g.adressen.map((a) => esc(a.adresse) + " (" + esc(a.geraet) + ")").join("<br>") || "–"}</span></div>
          <div><span>Server Center</span><span class="mono">http://${esc(g.hostname)}.local:8770</span></div>
          <div><span>Standby</span><span style="color:${u.standby_aus ? "var(--gut)" : "var(--warn)"}">${u.standby_aus ? "Aus – läuft durchgehend" : "Nicht gesperrt"}</span></div>
        </div>
      </section>
      <section class="karte">
        <h2>Sicherheit</h2>
        <div class="zeile"><div class="mitte"><span>Firewall</span><span class="leise klein">Offen: ${esc(s.offen.join(", ") || "nichts")}</span></div>
          <span class="marke-klein ${s.firewall ? "gut" : "warn"}">${s.firewall ? "Aktiv" : "Aus"}</span></div>
        <div class="zeile"><div class="mitte"><span>SSH-Zugang</span><span class="leise klein">Anmelden per Terminal vom Hauptrechner</span></div>
          <button class="schalter" aria-label="SSH-Zugang" aria-pressed="${s.ssh}" data-a="ssh"></button></div>
        <div class="zeile"><div class="mitte"><span>Port freigeben</span><span class="leise klein">Für eigene Dienste (z. B. einen Spieleserver)</span></div>
          <button data-a="port">Port …</button></div>
        <div class="zeile"><div class="mitte"><span>Passwort des Server Centers</span><span class="leise klein">Gilt am Bildschirm und im Heimnetz</span></div>
          <button data-a="passwort">Ändern</button></div>
      </section>
      <section class="karte">
        <h2>Werkzeuge</h2>
        <div class="raster" style="--min:120px;gap:10px">
          <button style="min-height:88px;flex-direction:column" data-a="befehl">${werkzeugIcon("terminal")}Befehl ausführen</button>
          <button style="min-height:88px;flex-direction:column" data-a="dateien">${werkzeugIcon("ordner")}Dateien</button>
          <button style="min-height:88px;flex-direction:column" data-a="protokoll">${werkzeugIcon("liste")}Systemprotokoll</button>
        </div>
      </section>
    </div>`;
  const neuLaden = () => { if (aktuell(nr)) systemAnsicht(el, nr); };
  binde(el, {
    energie: async (b) => {
      const neu = b.dataset.wert === "reboot";
      if (!(await frage(neu ? "Neu starten?" : "Herunterfahren?", neu ? "Webseiten und Dienste sind für etwa eine Minute nicht erreichbar." : "Der Server bleibt aus, bis du ihn wieder einschaltest.", neu ? "Neu starten" : "Herunterfahren", !neu))) return;
      if (await versuche(() => api("POST", "/api/system/energie", { aktion: b.dataset.wert }))) {
        app.innerHTML = `<div class="mitte-seite"><div class="leer">${neu ? "Startet neu … die Seite lädt gleich von selbst." : "Fährt herunter."}</div></div>`;
        if (neu) setTimeout(start, 60000);
      }
    },
    kanal: async (b) => {
      if (b.dataset.wert === u.kanal) return;
      const test = b.dataset.wert === "test";
      if (!(await frage(test ? "Zum Testkanal wechseln?" : "Zum stabilen Kanal wechseln?", test ? "Im Testkanal kommen Neuerungen früher an, können aber noch Fehler haben." : "Der stabile Kanal bekommt nur freigegebene Versionen.", "Wechseln"))) return;
      const r = await versuche(() => api("POST", "/api/system/kanal", { kanal: b.dataset.wert }));
      if (r) auftrag(r.auftrag, "Kanal wechseln", neuLaden);
    },
    pruefen: async () => { const r = await versuche(() => api("POST", "/api/system/update/pruefen", {})); if (r) auftrag(r.auftrag, "Nach Updates suchen"); },
    installieren: async () => { const r = await versuche(() => api("POST", "/api/system/update/installieren", {})); if (r) auftrag(r.auftrag, "Update installieren", neuLaden); },
    alleneuerungen: () => oeffneDialog(`<h2>Neuerungen</h2><div style="max-height:60vh;overflow:auto;display:flex;flex-direction:column;gap:18px">${d.neuerungen.map((n) => `<div>
        <h3>${esc(n.titel)}</h3><span class="leise klein">${esc(new Date(n.datum).toLocaleDateString("de-DE"))}</span>
        <ul class="neu" style="margin-top:8px">${[...(n.neu || []), ...(n.verbessert || []), ...(n.behoben || [])].map((p) => `<li>${esc(p)}</li>`).join("")}</ul></div>`).join("")}</div>
      <div class="reihe" style="justify-content:flex-end"><button data-a="schliessen">Schließen</button></div>`),
    autoneustart: async (b) => {
      const an = b.getAttribute("aria-pressed") !== "true";
      if (await versuche(() => api("POST", "/api/system/auto-neustart", { an }), an ? "Nächtlicher Neustart für Updates ist an" : "Updates werden erst beim nächsten Neustart aktiv")) b.setAttribute("aria-pressed", an);
    },
    ssh: async (b) => {
      const an = b.getAttribute("aria-pressed") !== "true";
      if (await versuche(() => api("POST", "/api/system/ssh", { an }), an ? "SSH eingeschaltet" : "SSH ausgeschaltet")) b.setAttribute("aria-pressed", an);
    },
    port: () => oeffneDialog(`<form class="karte" style="padding:0" data-a="los"><h2>Port in der Firewall</h2>
        <p class="leise klein" style="margin:0">Webseiten brauchen das nicht – 80 und 443 sind schon offen. Damit der Port auch aus dem Internet erreichbar ist, muss er zusätzlich im Router freigegeben werden.</p>
        <label class="feld">Port (TCP)<input type="number" name="port" min="1" max="65535" required></label>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="zu">Schließen (sperren)</button><button class="haupt" type="submit">Öffnen</button></div></form>`, {
      los: async (form) => { if (await versuche(() => api("POST", "/api/system/port", { port: Number(new FormData(form).get("port")), an: true }), "Port geöffnet")) { dialog.close(); neuLaden(); } },
      zu: async () => {
        const port = Number(dialogInhalt.querySelector("[name=port]").value);
        if (await versuche(() => api("POST", "/api/system/port", { port, an: false }), "Port gesperrt")) { dialog.close(); neuLaden(); }
      },
    }),
    hostname: () => oeffneDialog(`<form class="karte" style="padding:0" data-a="los"><h2>Name im Netzwerk</h2>
        <label class="feld">Name<input type="text" name="name" value="${esc(g.hostname)}" pattern="[a-z0-9][a-z0-9-]{0,62}" required class="mono"></label>
        <p class="leise klein" style="margin:0">Danach ist der Server unter http://<i>name</i>.local:8770 erreichbar.</p>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="haupt" type="submit">Speichern</button></div></form>`, {
      los: async (form) => { if (await versuche(() => api("POST", "/api/system/hostname", { name: new FormData(form).get("name") }), "Gespeichert")) { dialog.close(); neuLaden(); } },
    }),
    passwort: () => oeffneDialog(`<form class="karte" style="padding:0" data-a="los"><h2>Passwort ändern</h2>
        <label class="feld">Bisheriges Passwort<input type="password" name="alt" required autocomplete="current-password"></label>
        <label class="feld">Neues Passwort (mindestens 8 Zeichen)<input type="password" name="neu" minlength="8" required autocomplete="new-password"></label>
        <div class="reihe" style="justify-content:flex-end"><button type="button" data-a="schliessen">Abbrechen</button><button class="haupt" type="submit">Ändern</button></div></form>`, {
      los: async (form) => { const f = new FormData(form); if (await versuche(() => api("POST", "/api/passwort", { alt: f.get("alt"), neu: f.get("neu") }), "Passwort geändert")) dialog.close(); },
    }),
    befehl: () => befehlDialog(),
    dateien: () => oeffneDialog(`<h2>Dateien</h2><div class="reihe"><button class="gross" data-a="w">Webseiten</button><button class="gross" data-a="s">Skripte</button></div>
        <div class="reihe" style="justify-content:flex-end"><button data-a="schliessen">Schließen</button></div>`,
      { w: () => dateiDialog("webseiten", ""), s: () => dateiDialog("skripte", "") }),
    protokoll: () => protokollDialog(""),
  });
}

function werkzeugIcon(n) {
  const p = { terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>',
    ordner: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    liste: '<path d="M4 5h16M4 10h16M4 15h10M4 20h7"/>' }[n];
  return `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="var(--akzent)" stroke-width="1.8" aria-hidden="true">${p}</svg>`;
}

function befehlDialog(verlauf = "") {
  oeffneDialog(`<h2>Befehl ausführen</h2>
    <p class="leise klein" style="margin:0">Läuft als Administrator, höchstens 2 Minuten. Für Dauerhaftes lieber ein Skript anlegen.</p>
    <div class="konsole"><pre id="bf-aus" style="min-height:200px">${esc(verlauf)}</pre></div>
    <form class="reihe" data-a="los"><input type="text" id="bf-ein" class="mono" placeholder="z. B. df -h" style="flex:1;width:auto" autocomplete="off" aria-label="Befehl">
      <button class="haupt" type="submit">Ausführen</button></form>
    <div class="reihe" style="justify-content:flex-end"><button data-a="schliessen">Schließen</button></div>`, {
    los: async () => {
      const ein = document.getElementById("bf-ein"), aus = document.getElementById("bf-aus");
      const befehl = ein.value.trim();
      if (!befehl) return;
      aus.textContent += `$ ${befehl}\n…\n`;
      const r = await versuche(() => api("POST", "/api/system/befehl", { befehl }));
      aus.textContent = aus.textContent.replace(/…\n$/, "") + (r ? r.ausgabe + (r.rueckgabe ? `(Rückgabewert ${r.rueckgabe})\n` : "") : "");
      aus.scrollTop = aus.scrollHeight;
      ein.value = "";
      ein.focus();
    },
  });
  document.getElementById("bf-ein").focus();
}

async function protokollDialog(dienst) {
  const r = await versuche(() => api("GET", "/api/system/protokoll?dienst=" + encodeURIComponent(dienst)));
  if (!r) return;
  oeffneDialog(`<div class="reihe" style="justify-content:space-between"><h2>Systemprotokoll</h2>
      <select id="pr-dienst" style="width:auto" aria-label="Dienst">${["", "caddy", "mariadb", "php-fpm", "gibeon-center", "gibeon-kiosk", "sshd", "rpm-ostreed"].map((x) =>
        `<option value="${x}" ${x === dienst ? "selected" : ""}>${x || "Alles"}</option>`).join("")}</select></div>
    <div class="konsole"><pre id="pr-text" style="max-height:60vh">${esc(r.text)}</pre></div>
    <div class="reihe" style="justify-content:flex-end"><button data-a="schliessen">Schließen</button></div>`);
  document.getElementById("pr-dienst").addEventListener("change", (ev) => protokollDialog(ev.target.value));
  const pre = document.getElementById("pr-text");
  pre.scrollTop = pre.scrollHeight;
}

// ---------------------------------------------------------------- Gibeon Remote

async function remoteAnsicht(el, nr) {
  let d;
  try { d = await api("GET", "/api/remote"); } catch (e) { el.innerHTML = `<div class="leer">${esc(e.message)}</div>`; return; }
  if (!aktuell(nr)) return;
  el.innerHTML = `
    <div class="kopf"><div><h1>Gibeon Remote</h1><div class="unter">PCs mit dem Handy einschalten – auch von unterwegs. Der Server sendet dann das Weck-Signal im Heimnetz.</div></div></div>
    <div class="spalten">
      <div class="haupt">
        <section class="karte hell">
          <div class="titel"><h2>App aufs Handy holen</h2></div>
          <p class="leise" style="margin:0">Mit der Handy-Kamera scannen – die App kommt direkt von diesem Server. Android fragt einmal, ob der Browser Apps installieren darf.</p>
          <div id="remote-app"></div>
        </section>
        <section class="karte hell">
          <div class="titel"><h2>Handy mit dem Server koppeln</h2></div>
          <p class="leise" style="margin:0">Erst den PC in Gibeon OS koppeln (Systemsteuerung › Gibeon Remote). Dann in der App unter „Unterwegs“ diesen Code scannen.</p>
          <form class="reihe" data-a="qr" style="align-items:flex-end">
            <label class="feld" style="flex:1">Webadresse des Servers<input type="url" name="adresse" value="${esc(d.adresse)}" placeholder="https://meinserver.duckdns.org" required></label>
            <button class="haupt" type="submit">QR-Code zeigen</button>
          </form>
          <div id="remote-qr"></div>
        </section>
      </div>
      <aside class="karte seite" style="padding:16px;gap:8px;max-width:340px">
        <div class="ueberschrift-klein">So funktioniert es</div>
        <div class="leise klein" style="padding:0 8px">Die App schickt „PC einschalten“ an diese Adresse. Der Server weckt den PC per Wake-on-LAN – er muss dazu im selben Heimnetz hängen wie der PC (z. B. beide an der eero).</div>
        <div class="leise klein" style="padding:0 8px">Ausschalten, Neustart und Sperren reicht der Server an den PC weiter. Das darf nur ein Handy, das auch mit dem PC gekoppelt ist.</div>
        <div class="leise klein" style="padding:0 8px">Handy verloren? „Neuer Schlüssel“ – danach müssen alle Handys den Code neu scannen.</div>
      </aside>
    </div>`;
  const zeige = (r) => {
    const box = el.querySelector("#remote-qr");
    box.innerHTML = `<div class="reihe" style="gap:20px;align-items:center;margin-top:8px">
      <div style="width:220px;height:220px;background:#fff;border-radius:16px;padding:8px;box-sizing:border-box" role="img" aria-label="QR-Code für Gibeon Remote">${r.svg}</div>
      <div style="display:flex;flex-direction:column;gap:8px"><span class="mono klein">${esc(r.url)}</span>
        <button class="gefahr" data-a="neu">Neuer Schlüssel</button></div></div>`;
    binde(box, {
      neu: async () => {
        if (!confirm("Neuen Schlüssel erzeugen? Alle gekoppelten Handys müssen den Code danach neu scannen.")) return;
        const adresse = el.querySelector("input[name=adresse]").value;
        const r2 = await versuche(() => api("POST", "/api/remote/neu", { adresse }), "Neuer Schlüssel erzeugt");
        if (r2) zeige(r2);
      },
    });
  };
  const app = async (adresse) => {
    const box = el.querySelector("#remote-app");
    if (!adresse) { box.innerHTML = `<div class="leise klein">Unten die Webadresse des Servers eintragen, dann erscheint hier der Code.</div>`; return; }
    let r;
    try { r = await api("POST", "/api/remote/app", { adresse }); } catch (e) { box.innerHTML = `<div class="leise klein">${esc(e.message)}</div>`; return; }
    if (!aktuell(nr)) return;
    box.innerHTML = `<div class="reihe" style="gap:20px;align-items:center;margin-top:8px">
      <div style="width:180px;height:180px;background:#fff;border-radius:16px;padding:8px;box-sizing:border-box" role="img" aria-label="QR-Code zum Herunterladen der App">${r.svg}</div>
      <div style="display:flex;flex-direction:column;gap:8px"><a class="mono klein" href="${esc(r.url)}">${esc(r.url)}</a></div></div>`;
  };
  app(d.adresse);
  binde(el, {
    qr: async (form) => {
      const adresse = new FormData(form).get("adresse");
      const r = await versuche(() => api("POST", "/api/remote/qr", { adresse }));
      if (r) { zeige(r); app(adresse); }
    },
  });
}

const ANSICHTEN = { uebersicht, shop: shopAnsicht, webseiten: webseitenAnsicht, skripte: skripteAnsicht, freigaben: freigabenAnsicht, datenbanken: datenbankenAnsicht, remote: remoteAnsicht, system: systemAnsicht };

// Sprache wie der Browser (Deutsch, sonst Englisch). Die Seite ist deutsch geschrieben;
// i18n/gibeon-i18n-dom.js übersetzt alles Sichtbare – auch Meldungen des Servers.
(async () => {
  try {
    if (window.GibeonI18n && GibeonI18n.pickLang("") !== "de") {
      const r = await fetch("i18n/en.json");
      if (r.ok) GibeonI18n.start(await r.json(), "");
    }
  } catch (e) { /* ohne Übersetzung weiter */ }
  start();
})();
