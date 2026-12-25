'use strict';
// WhatsApp läuft mit derselben Electron-Laufzeit, ist aber eine eigene App (whatsapp/)
if (process.argv.includes('--whatsapp')) {
  require('./whatsapp/main.js');
  return;   // eslint-disable-line no-unreachable -- CommonJS: Rest des Browsers nicht laden
}
// Discord (Discord Web im Gibeon-Look) ebenso – eigene App in discord/
if (process.argv.includes('--discord')) {
  require('./discord/main.js');
  return;   // eslint-disable-line no-unreachable -- CommonJS: Rest des Browsers nicht laden
}
// Mini-Player (Widget): eigene kleine App in miniplayer/ – Chromium mit H.264 für Twitch
if (process.argv.includes('--miniplayer')) {
  require('./miniplayer/main.js');
  return;   // eslint-disable-line no-unreachable -- CommonJS: Rest des Browsers nicht laden
}
// Browser – Hauptprozess.
// Jedes Fenster: unten die Tabs (je ein WebContentsView), darüber die Oberfläche (ui/), ein
// durchsichtiger WebContentsView. Öffnet die Oberfläche ein Menü, wird sie kurz fensterhoch.

const path = require('path');
const { T, attach: attachI18n, lang: I18N_LANG } = require('./i18n');
const fs = require('fs');
const { pathToFileURL } = require('url');
const {
  app, BaseWindow, BrowserWindow, WebContentsView, ipcMain, session, protocol, net, clipboard, shell, nativeTheme,
  safeStorage, Notification, Menu, dialog,
} = require('electron');
const { Store, ENGINES } = require('./store');
const { Extensions, flattenItems, STORE_URL } = require('./extensions');
const { Passwords } = require('./passwords');
const importer = require('./import-bookmarks');
const tools = require('./page-tools');

const APP_DIR = __dirname;
const START_URL = 'creative://start/';
const arg = (name) => (process.argv.find((a) => a.startsWith(`--${name}=`)) || '').split('=').slice(1).join('=');
const SELFTEST = arg('creative-selftest');

// ---- Chromium-Schalter (vor „ready“) ----------------------------------------------------------
// Web-App-Modus (z. B. WhatsApp, Claude): eigenes Fenster ohne Tabs und Adressleiste, eigene
// Anmeldedaten und eigenes Taskleisten-Symbol (--class=creative-whatsapp …).
const APP_URL = arg('app');
const APP_NAME = (arg('app-name') || '').replace(/[^a-z0-9-]/gi, '') || (APP_URL ? (() => {
  try { return new URL(APP_URL).hostname.replace(/^www\./, '').replace(/[^a-z0-9]+/gi, '-'); } catch (_) { return 'webapp'; }
})() : '');
app.setPath('userData', APP_URL
  ? path.join(app.getPath('appData'), 'creative-browser', 'apps', APP_NAME)
  : path.join(app.getPath('appData'), 'creative-browser'));
// Den Ordner sofort anlegen: Die Sperre gegen einen zweiten Start liegt darin – fehlt er beim
// allerersten Start, schlägt sie fehl und der Browser würde sich still beenden.
try { fs.mkdirSync(app.getPath('userData'), { recursive: true }); } catch (_) { /* meldet die Sperre unten */ }
// Web-Apps (Claude …) bekommen eine eigene App-Kennung (Wayland app_id = creative-<name>),
// damit sie in der Taskleiste nicht mit den Browserfenstern gestapelt werden.
if (APP_URL && typeof app.setDesktopName === 'function') {
  app.setDesktopName(`creative-${APP_NAME}.desktop`);
  process.env.CHROME_DESKTOP = `creative-${APP_NAME}.desktop`;
}
app.commandLine.appendSwitch('ozone-platform-hint', 'auto');
app.commandLine.appendSwitch('enable-wayland-ime');
app.commandLine.appendSwitch('enable-gpu-rasterization');
// Videos über die Grafikkarte entschlüsseln (VA-API: AMD und Intel). Mit dem NVIDIA-Treiber
// übernimmt der Prozessor – H.264 in 1080p60 schafft jeder aktuelle Prozessor flüssig.
const nvidia = fs.existsSync('/proc/driver/nvidia/version');
if (!nvidia && !SELFTEST) {
  app.commandLine.appendSwitch('enable-features',
    'VaapiVideoDecoder,VaapiVideoDecodeLinuxGL,AcceleratedVideoDecodeLinuxGL,AcceleratedVideoDecodeLinuxZeroCopyGL');
}
if (SELFTEST) app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
protocol.registerSchemesAsPrivileged([
  { scheme: 'creative', privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true } },
]);

process.on('uncaughtException', (e) => console.error('Browser – Fehler:', e && e.stack || e));
process.on('unhandledRejection', (e) => console.error('Browser – Fehler:', e && e.stack || e));

// ---- Design von Gibeon OS: Graphit (dunkel) / Porzellan (hell) + Akzentfarbe -------------------
// Gleiche Quelle wie Taskleiste und Systemsteuerung: ~/.config/creative-os/look.conf
const ACCENTS = { blau: ['#8fb3ff', '#4f5be3'], gruen: ['#6fdcc0', '#1f9e7f'], orange: ['#ffb07a', '#d9773a'], lila: ['#c3a6ff', '#7c4ddb'], grau: ['#444448', '#505055'] };
const lookFile = () => path.join(process.env.XDG_CONFIG_HOME || path.join(app.getPath('home'), '.config'), 'creative-os', 'look.conf');
function readLook() {
  // Aurora (seit Dez. 2026): Gibeon OS ist immer hell mit Akzent Indigo – alte Einstellungen zählen nicht mehr
  return lookFor('porzellan', 'blau');
  /* eslint-disable no-unreachable */
  let design = 'graphit';
  let accent = 'blau';
  try {
    const text = fs.readFileSync(lookFile(), 'utf8');
    const d = /^\s*design\s*=\s*(\w+)/m.exec(text);
    const a = /^\s*accent\s*=\s*(\w+)/m.exec(text);
    if (d && (d[1] === 'graphit' || d[1] === 'porzellan')) design = d[1];
    if (d && d[1] === 'obsidian') design = 'graphit';   // Obsidian: dunkel wie Graphit
    if (a && ACCENTS[a[1]]) accent = a[1];
  } catch (_) { /* noch nie geändert: Graphit/blau */ }
  return lookFor(design, accent);
}
function lookFor(design, accent) {
  design = 'porzellan'; accent = 'blau';     // Aurora: fest hell mit Indigo
  const light = design === 'porzellan';
  const pick = (name) => ACCENTS[name][light ? 1 : 0];
  return { design, accent, light, accentColor: pick(accent), privateColor: pick(accent === 'lila' ? 'orange' : 'lila'),
    ground: light ? '#e8eaf1' : '#12151b', surface: light ? '#ffffff' : '#1c2029' };
}
let look = null;
function setLook(next) {
  look = next;
  nativeTheme.themeSource = look.light ? 'light' : 'dark';   // Seiten (prefers-color-scheme), Startseite, Bedienelemente
  for (const w of windows) w.applyLook();
}
function watchLook() {
  fs.watchFile(lookFile(), { interval: 1500 }, () => {
    const next = readLook();
    if (next.design !== look.design || next.accent !== look.accent) setLook(next);
  });
}

// Lautstärke-Verstärker: läuft in einer eigenen, für die Seite unsichtbaren Welt
const BOOST_WORLD = 1001;
function boostScript(g) {
  return `(() => {
    const w = window;
    if (!w.__creativeBoost) {
      const ctx = new AudioContext();
      const gains = [];
      const done = new WeakSet();
      // Fremde Videos ohne Freigabe (CORS) würden über den Verstärker stumm – die bleiben unangetastet
      const allowed = (el) => {
        const src = el.currentSrc || el.src || '';
        if (!src || src.startsWith('blob:') || src.startsWith('data:')) return true;
        try { return new URL(src, location.href).origin === location.origin || !!el.crossOrigin; } catch (e) { return false; }
      };
      const hook = (el) => {
        if (done.has(el) || !allowed(el)) return;
        try {
          const source = ctx.createMediaElementSource(el);
          const gain = ctx.createGain();
          gain.gain.value = w.__creativeBoost.g;
          source.connect(gain).connect(ctx.destination);
          gains.push(gain);
          done.add(el);
        } catch (e) { done.add(el); }
      };
      const scan = () => document.querySelectorAll('video, audio').forEach(hook);
      w.__creativeBoost = { g: 1, ctx, gains, scan };
      new MutationObserver(scan).observe(document.documentElement, { childList: true, subtree: true });
      document.addEventListener('play', (e) => { if (e.target instanceof HTMLMediaElement) { hook(e.target); ctx.resume(); } }, true);
    }
    const b = w.__creativeBoost;
    b.g = ${Number(g)};
    b.scan();
    b.gains.forEach((n) => { n.gain.value = b.g; });
    b.ctx.resume();
    return b.gains.length;
  })()`;
}

let store;
let extensions = null;   // Chrome-Erweiterungen (nur normale Sitzung)
let passwords;
const readerPages = new Map();      // creative://lesen/<n> → HTML der Leseansicht
let nextReaderId = 1;
const sponsorCache = new Map();     // YouTube-Video → Abschnitte (SponsorBlock)
const SB_WORLD = 1002;
const windows = new Set();
const downloads = [];

// Download-Ordner: der XDG-Ordner „Downloads“ – nie der persönliche Ordner selbst. Fehlt
// user-dirs.dirs oder zeigt XDG_DOWNLOAD_DIR auf $HOME (so liefert es Electron dann), landen
// Downloads in ~/Downloads; der Ordner wird bei Bedarf angelegt.
function downloadDir() {
  const home = app.getPath('home');
  let dir = '';
  try {
    const conf = fs.readFileSync(path.join(process.env.XDG_CONFIG_HOME || path.join(home, '.config'), 'user-dirs.dirs'), 'utf8');
    const m = conf.match(/^XDG_DOWNLOAD_DIR="?([^"\n]*)"?/m);
    if (m) dir = m[1].replace(/^\$HOME/, home);
  } catch (_) { /* keine user-dirs.dirs */ }
  if (!dir || path.resolve(dir) === path.resolve(home)) dir = path.join(home, 'Downloads');
  try { fs.mkdirSync(dir, { recursive: true }); } catch (_) { return app.getPath('downloads'); }
  return dir;
}
let nextTabId = 1;
let nextPromptId = 1;
const closedTabs = [];

// Kein „Electron“ in der Browserkennung – manche Seiten sperren sonst eingebettete Browser aus
function cleanUserAgent(ua) {
  return ua.replace(/ Electron\/\S+/, '').replace(/ (creative-browser|Creative Browser|Browser)\/\S+/i, '');
}

function startpageDir() {
  for (const d of [path.join(APP_DIR, '..', '..', 'browser', 'startpage'), path.join(APP_DIR, '..', '..', '..', 'browser', 'startpage'),
    '/usr/share/creative-os/startpage']) {
    if (fs.existsSync(path.join(d, 'index.html'))) return d;
  }
  return null;
}

function errorPage(u) {
  const q = new URL(u).searchParams;
  const target = q.get('u') || '';
  const reason = q.get('r') || '';
  const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  return `<!doctype html><html lang="${I18N_LANG}"><head><meta charset="utf-8"><title>${T('Seite nicht erreichbar')}</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#eef0f8;color:#1b1f3a;font:15px Arial,sans-serif}
main{max-width:520px;padding:32px}h1{font-size:24px}p{opacity:.75;line-height:1.5}code{word-break:break-all}
a{display:inline-block;margin-top:16px;padding:10px 18px;border-radius:12px;background:#4f5be3;color:#ffffff;text-decoration:none;font-weight:700}</style>
</head><body><main><h1>${T('Diese Seite ist gerade nicht erreichbar')}</h1>
<p><code>${esc(target)}</code></p><p>${esc(reason)}</p>
<p>${T('Prüfe die Internetverbindung oder die Adresse und versuche es noch einmal.')}</p>
<a href="${esc(target)}">${T('Erneut versuchen')}</a></main></body></html>`;
}

const ERRORS = {
  '-105': T('Die Adresse wurde nicht gefunden (DNS).'),
  '-106': T('Keine Internetverbindung.'),
  '-102': T('Die Verbindung wurde abgelehnt.'),
  '-118': T('Die Verbindung hat zu lange gedauert.'),
  '-137': T('Die Adresse wurde nicht gefunden.'),
  '-200': T('Das Sicherheitszertifikat der Seite ist ungültig.'),
  '-201': T('Das Sicherheitszertifikat der Seite ist abgelaufen oder noch nicht gültig.'),
  '-202': T('Das Sicherheitszertifikat der Seite stammt von keiner vertrauenswürdigen Stelle.'),
};

// ---- Chrome-Erweiterungen -----------------------------------------------------------------------
// Erweiterungen öffnen Tabs und Fenster über diese Haken – sie landen in unseren Browserfenstern.
function setupExtensions(ses) {
  const winOfBase = (bw) => [...windows].find((w) => w.win === bw) || null;
  const tabOf = (wc) => { for (const w of windows) { const t = w.tabs.find((x) => x.wc === wc); if (t) return t; } return null; };
  const normalWin = (id) => [...windows].find((w) => !w.isPrivate && !w.appMode && w.win.id === id)
    || [...windows].find((w) => !w.isPrivate && !w.appMode && w.win.isFocused())
    || [...windows].find((w) => !w.isPrivate && !w.appMode);
  const x = new Extensions(ses, app.getPath('userData'), {
    createTab: (d) => {
      const w = normalWin(d.windowId) || new Win({ urls: [] });
      const t = w.addTab(d.url || START_URL, { background: d.active === false });
      return [t.wc, w.win];
    },
    selectTab: (wc) => { const t = tabOf(wc); if (t) { t.win.activate(t); t.win.win.focus(); } },
    removeTab: (wc) => { const t = tabOf(wc); if (t) t.win.closeTab(t); },
    createWindow: (d) => {
      const urls = d.url ? [].concat(d.url) : null;
      return new Win({ urls }).win;
    },
    removeWindow: (bw) => { const w = winOfBase(bw); if (w) w.win.close(); },
    changed: () => broadcast(),
  });
  return x;
}

// ---- Sitzungen (normal / privat) ----------------------------------------------------------------
const preparedSessions = new WeakSet();

function prepareSession(ses, isPrivate) {
  if (preparedSessions.has(ses)) return;
  preparedSessions.add(ses);
  ses.setUserAgent(cleanUserAgent(ses.getUserAgent()));
  // Chrome-Erweiterungen aus dem Chrome Web Store – nur im normalen Browser (nicht privat, keine Web-App)
  if (!isPrivate && !APP_URL && !extensions) extensions = setupExtensions(ses);
  // Passwörter ausfüllen und speichern (nur in normalen Fenstern) – siehe preload-pass.js
  if (!isPrivate) {
    try {
      ses.registerPreloadScript({ type: 'frame', id: 'creative-pass', filePath: path.join(APP_DIR, 'preload-pass.js') });
    } catch (e) { console.error('Browser: Passwort-Preload:', e.message); }
  }
  // Passkeys: Electron hat kein Auswahlfenster – siehe preload-passkey.js (auch im privaten Fenster)
  try {
    ses.registerPreloadScript({ type: 'frame', id: 'gibeon-passkey', filePath: path.join(APP_DIR, 'preload-passkey.js') });
  } catch (e) { console.error('Browser: Passkey-Preload:', e.message); }
  try { ses.setSpellCheckerLanguages(['de-DE']); } catch (_) { /* Wörterbuch nicht verfügbar */ }

  ses.protocol.handle('creative', (req) => {
    const u = new URL(req.url);
    if (u.host === 'lesen') {
      const html = readerPages.get(u.pathname.replace(/^\/+/, ''));
      return html ? new Response(html, { headers: { 'content-type': 'text/html; charset=utf-8' } })
        : new Response(T('Leseansicht abgelaufen – Seite neu öffnen.'), { status: 404 });
    }
    if (u.host === 'fehler') {
      return new Response(errorPage(req.url), { headers: { 'content-type': 'text/html; charset=utf-8' } });
    }
    const dir = startpageDir();
    if (u.host !== 'start' || !dir) return new Response('Nicht gefunden', { status: 404 });
    const name = decodeURIComponent(u.pathname.replace(/^\/+/, '')) || 'index.html';
    const file = path.normalize(path.join(dir, name));
    if (!file.startsWith(dir)) return new Response('Nicht erlaubt', { status: 403 });
    if (name === 'index.html') {
      // Suchfeld der Startseite nutzt die eingestellte Suchmaschine
      const engine = store.engine().url.split('?')[0];
      const html = fs.readFileSync(file, 'utf8').replace(/action="[^"]*"/, `action="${engine}"`)
        .replace('</body>', `${require('./i18n').scriptTag()}</body>`);   // Englisch: Übersetzer dazu
      return new Response(html, { headers: { 'content-type': 'text/html; charset=utf-8' } });
    }
    return net.fetch(pathToFileURL(file).toString());
  });

  // Berechtigungen: Vollbild u. Ä. sofort, Kamera/Mikrofon/Standort/Mitteilungen nach Rückfrage
  const AUTO = new Set(['fullscreen', 'clipboard-sanitized-write', 'pointerLock', 'keyboardLock', 'speaker-selection']);
  ses.setPermissionRequestHandler((wc, permission, callback, details) => {
    if (AUTO.has(permission)) return callback(true);
    if (permission === 'serial' && mblockSerial(details.requestingUrl || wc.getURL())) return callback(true);
    const origin = originOf(details.requestingUrl || wc.getURL());
    const key = `${origin}|${permission}`;
    const remembered = isPrivate ? undefined : store.data.permissions[key];
    if (typeof remembered === 'boolean') return callback(remembered);
    const w = windowOf(wc);
    if (!w || !origin) return callback(false);
    w.askPermission(origin, permission, details, (allow, remember) => {
      if (remember && !isPrivate) { store.data.permissions[key] = allow; store.save(); }
      callback(allow);
    });
  });
  ses.setPermissionCheckHandler((wc, permission, requestingOrigin) => {
    if (AUTO.has(permission)) return true;
    if (permission === 'serial' && mblockSerial(requestingOrigin)) return true;
    return store.data.permissions[`${originOf(requestingOrigin)}|${permission}`] === true;
  });

  if (APP_NAME === 'mblock' && APP_URL) setupMblockSerial(ses);

  ses.on('will-download', (_e, item, wc) => {
    const dir = downloadDir();
    let name = item.getFilename() || 'download';
    let target = path.join(dir, name);
    for (let i = 1; fs.existsSync(target); i += 1) {
      const ext = path.extname(name);
      target = path.join(dir, `${path.basename(name, ext)} (${i})${ext}`);
    }
    item.setSavePath(target);
    const d = { id: downloads.length + 1, name: path.basename(target), path: target, received: 0,
      total: item.getTotalBytes(), state: 'progressing', paused: false, item, private: isPrivate };
    downloads.unshift(d);
    item.on('updated', (_ev, state) => {
      d.state = state; d.received = item.getReceivedBytes(); d.total = item.getTotalBytes(); d.paused = item.isPaused();
      broadcast();
    });
    item.once('done', (_ev, state) => {
      d.state = state; d.received = item.getReceivedBytes();
      broadcast();
    });
    const w = windowOf(wc);
    if (w) w.send('download-started', d.name);
    // Leeres Hilfsfenster (Download aus einer Web-App) wieder schließen
    const popup = wc && BrowserWindow.fromWebContents(wc);
    if (popup && ![...windows].some((x) => x.win === popup) && /^(about:blank)?$/.test(wc.getURL())) {
      setTimeout(() => { if (!popup.isDestroyed()) popup.close(); }, 800);
    }
    broadcast();
  });
}

// ---- mBlock (Kinder-Launcher): Roboter am USB-Kabel ------------------------------------------------
// Die Webversion von mBlock verbindet sich per „Direktverbindung“ (Web Serial) oder über mLink.
// Für die Direktverbindung braucht Electron eine eigene Portauswahl: Nur im mBlock-Fenster und nur
// für Seiten von mblock.cc/makeblock.com wird der Roboter ohne Rückfrage gewählt – Kinder sollen
// keine Gerätelisten verstehen müssen. Überall sonst bleibt Web Serial aus.
const MBLOCK_SITES = /(^|\.)(mblock\.cc|makeblock\.com)$/i;
// USB-Seriell-Chips von mBot, CyberPi, Ranger, Arduino: CH340, CP210x, FTDI, Arduino, Espressif
const MBLOCK_VENDORS = new Set([0x1a86, 0x10c4, 0x0403, 0x2341, 0x2a03, 0x303a]);

function mblockSerial(u) {
  if (APP_NAME !== 'mblock' || !APP_URL) return false;
  try { return new URL(u).protocol === 'https:' && MBLOCK_SITES.test(new URL(u).hostname); } catch (_) { return false; }
}

function setupMblockSerial(ses) {
  const known = (p) => {
    const v = String(p.vendorId || '');
    return MBLOCK_VENDORS.has(parseInt(v, 10)) || MBLOCK_VENDORS.has(parseInt(v, 16));
  };
  ses.on('select-serial-port', (event, ports, wc, callback) => {
    event.preventDefault();
    if (!mblockSerial(wc.getURL())) return callback('');
    const pick = ports.find(known) || ports.find((p) => /tty(USB|ACM)/.test(p.portName || '')) || null;
    callback(pick ? pick.portId : '');
  });
  ses.setDevicePermissionHandler((d) => d.deviceType === 'serial' && mblockSerial(d.origin));
}

function siteOf(u) {
  try {
    const h = new URL(u).hostname;
    return h.split('.').slice(-2).join('.');
  } catch (_) { return ''; }
}

function sameSite(a, b) {
  const x = siteOf(a);
  return !!x && x === siteOf(b);
}

function originOf(u) {
  try { return new URL(u).origin; } catch (_) { return ''; }
}

function windowOf(wc) {
  if (!wc) return null;
  for (const w of windows) {
    if (w.ui.webContents === wc || w.tabs.some((t) => t.wc === wc)) return w;
  }
  const host = wc.hostWebContents;
  return host ? windowOf(host) : [...windows][0] || null;
}

function broadcast() {
  for (const w of windows) w.pushState();
}

function toUrl(text) {
  const t = text.trim();
  if (!t) return START_URL;
  if (/^[a-z][a-z0-9+.-]*:/i.test(t) && !/^[^\s:]+:\d+/.test(t)) return t;
  if (/^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?(\/|$)/i.test(t)) return `http://${t}`;
  if (!/\s/.test(t) && /^[^\s/]+\.[a-z]{2,}(:\d+)?(\/.*)?$/i.test(t)) return `https://${t}`;
  return store.engine().url + encodeURIComponent(t);
}

function displayUrl(u) {
  if (!u || u.startsWith(START_URL) || u.startsWith('creative://fehler')) return '';
  return u;
}

const PERMISSION_NAMES = {
  media: T('Kamera und Mikrofon'), notifications: 'Mitteilungen anzeigen', geolocation: 'Deinen Standort',
  midi: T('MIDI-Geräte'), midiSysex: T('MIDI-Geräte'), 'display-capture': T('Deinen Bildschirm'), openExternal: T('Ein anderes Programm öffnen'),
  'idle-detection': 'Erkennen, ob du am PC bist', 'clipboard-read': 'Die Zwischenablage lesen', hid: T('Ein USB-Gerät'), serial: T('Ein serielles Gerät'), usb: T('Ein USB-Gerät'),
};

// ---- Fenster ---------------------------------------------------------------------------------
class Win {
  constructor({ isPrivate = false, urls = null, active = 0, ses = null, adopt = null, appMode = false } = {}) {
    this.isPrivate = isPrivate;
    this.appMode = appMode;
    this.ses = ses || (isPrivate ? session.fromPartition(`creative-privat-${Date.now()}`) : session.defaultSession);
    prepareSession(this.ses, isPrivate);
    const b = store.settings.bounds || {};
    this.win = new BaseWindow({
      width: b.width || 1360, height: b.height || 880, minWidth: 560, minHeight: 400,
      title: isPrivate ? 'Privates Fenster – Browser' : 'Browser',
      backgroundColor: look.ground,
      icon: fs.existsSync(path.join(APP_DIR, 'icon.png')) ? path.join(APP_DIR, 'icon.png') : undefined,
      show: true,
      autoHideMenuBar: true,
    });
    this.win.setMenuBarVisibility(false);
    if (b.maximized && !SELFTEST) this.win.maximize();
    this.ui = new WebContentsView({
      // Ohne Sandbox, damit preload-ui.js die Erweiterungsknöpfe (electron-chrome-extensions) laden kann.
      // Hier läuft nur die eigene Oberfläche (ui/index.html), nie eine Webseite; contextIsolation bleibt an.
      webPreferences: { preload: path.join(APP_DIR, 'preload-ui.js'), contextIsolation: true, sandbox: false },
    });
    this.ui.setBackgroundColor('#00000000');
    this.win.contentView.addChildView(this.ui);
    attachI18n(this.ui.webContents);      // Leiste und Menüs in der Sprache der Sitzung
    this.ui.webContents.loadFile(path.join(APP_DIR, 'ui', 'index.html'), { query: { privat: isPrivate ? '1' : '0', app: appMode ? '1' : '0' } });
    this.ui.webContents.on('before-input-event', (e, input) => { if (this.shortcut(input, null)) e.preventDefault(); });
    // Rechtsklick in die Adressleiste (oder ein anderes Feld der Leiste): Ausschneiden/Kopieren/Einfügen
    this.ui.webContents.on('context-menu', (_e, p) => {
      if (!p.isEditable) return;
      const f = p.editFlags || {};
      const wcu = this.ui.webContents;
      Menu.buildFromTemplate([
        { label: T('Ausschneiden'), accelerator: 'Ctrl+X', enabled: !!f.canCut, click: () => wcu.cut() },
        { label: T('Kopieren'), accelerator: 'Ctrl+C', enabled: !!f.canCopy, click: () => wcu.copy() },
        { label: T('Einfügen'), accelerator: 'Ctrl+V', enabled: !!f.canPaste, click: () => wcu.paste() },
        { type: 'separator' },
        { label: T('Alles auswählen'), accelerator: 'Ctrl+A', click: () => wcu.selectAll() },
      ]).popup({ window: this.win });
    });
    // Sobald die Leiste geladen ist, den vollen Stand schicken. Wichtig für herausgezogene Tabs:
    // deren Seite ist schon fertig geladen, ohne diesen Anstoß kam der erste Stand (mit
    // Lesezeichenleiste und Einstellungen) zu früh an und ging verloren.
    this.ui.webContents.on('did-finish-load', () => {
      clearTimeout(this.pushTimer);
      this.pushTimer = null;
      this.pushState();
    });
    this.tabs = [];
    this.active = null;
    this.chromeH = appMode ? 0 : 84;
    this.overlay = false;
    this.fullscreen = false;
    this.prompts = new Map();
    this.pushTimer = null;
    windows.add(this);

    this.sleepTimer = setInterval(() => this.checkSleep(), 60000);
    this.win.on('resize', () => this.layout());
    this.win.on('close', () => { if (!isPrivate && !appMode) this.remember(); });
    this.win.on('closed', () => {
      clearInterval(this.sleepTimer);
      for (const t of this.tabs) this.destroyTab(t);
      this.ui.webContents.close?.();
      windows.delete(this);
      if (!isPrivate && !appMode) saveSession();
    });

    if (adopt) {
      this.adoptTab(adopt);
    } else {
      const list = urls && urls.length ? urls : [START_URL];
      list.forEach((u, i) => this.addTab(u, { background: i !== Math.min(active, list.length - 1) }));
    }
    this.layout();
  }

  remember() {
    const [width, height] = this.win.getSize();
    store.settings.bounds = { width, height, maximized: this.win.isMaximized() };
    store.save();
  }

  applyLook() {
    this.win.setBackgroundColor(look.ground);
    for (const t of this.tabs) t.view.setBackgroundColor(look.light ? '#ffffff' : '#12151b');
    this.pushState();
  }

  send(channel, payload) {
    if (!this.ui.webContents.isDestroyed()) this.ui.webContents.send(channel, payload);
  }

  // ---- Anordnung ----
  layout() {
    const [w, h] = this.win.getContentSize();
    const top = this.fullscreen ? 0 : this.chromeH;
    for (const t of this.tabs) if (!t.sleeping) t.view.setVisible(t === this.active);
    if (this.active) this.active.view.setBounds({ x: 0, y: top, width: w, height: Math.max(0, h - top) });
    this.ui.setBounds({ x: 0, y: 0, width: w, height: this.fullscreen ? 0 : (this.overlay ? h : this.chromeH) });
  }

  // ---- Tabs ----
  addTab(url = START_URL, { background = false, webContents = null, index = null } = {}) {
    const view = webContents
      ? new WebContentsView({ webContents })
      : new WebContentsView({ webPreferences: { session: this.ses, sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: true } });
    const tab = { id: nextTabId++, view, wc: view.webContents, title: T('Neuer Tab'), url, favicon: '',
      loading: false, audible: false, muted: false, crashed: false, find: null, boost: 1, win: this,
      sleeping: false, lastActive: Date.now(), hasVideo: false, darkKey: null };
    view.setBackgroundColor(look.light ? '#ffffff' : '#12151b');
    const at = index == null ? (this.active ? this.tabs.indexOf(this.active) + 1 : this.tabs.length) : index;
    this.tabs.splice(at, 0, tab);
    this.win.contentView.addChildView(view, 0);   // unter der Oberfläche
    this.wire(tab);
    if (this.extOn()) extensions.addTab(tab.wc, this.win);
    if (!webContents) tab.wc.loadURL(url).catch(() => {});
    else tab.url = tab.wc.getURL() || url;
    if (!background || !this.active) this.activate(tab);
    else { view.setVisible(false); this.pushState(); }
    return tab;
  }

  // Ereignisse eines Tabs. Alles läuft über tab.win – so kann ein Tab in ein anderes Fenster wandern.
  wire(tab) {
    const wc = tab.wc;
    const upd = () => tab.win.pushState();
    wc.setUserAgent(cleanUserAgent(wc.getUserAgent()));
    wc.on('page-title-updated', (_e, title) => {
      tab.title = title; if (!tab.win.isPrivate) store.title(wc.getURL(), title); upd();
      if (tab === tab.win.active) tab.win.setTitle();
    });
    wc.on('page-favicon-updated', (_e, icons) => {
      tab.favicon = icons[0] || '';
      // Lesezeichen dieser Seite bekommt das echte Symbol (auch für ältere Lesezeichen ohne Symbol)
      if (tab.favicon && store.setBookmarkIcon(wc.getURL(), tab.favicon)) broadcast();
      upd();
    });
    wc.on('did-start-loading', () => { tab.loading = true; tab.crashed = false; upd(); });
    wc.on('did-stop-loading', () => {
      tab.loading = false; upd(); tab.win.applyBoost(tab);
      wc.executeJavaScript(tools.HAS_VIDEO_SCRIPT).then((v) => { if (tab.hasVideo !== !!v) { tab.hasVideo = !!v; upd(); } }).catch(() => {});
    });
    wc.on('dom-ready', () => { tab.darkKey = null; tab.win.applyDark(tab); });
    wc.on('did-finish-load', () => tab.win.applySponsor(tab));
    wc.on('did-navigate', (_e, url) => {
      tab.url = url; tab.favicon = url.startsWith('creative:') ? '' : tab.favicon;
      if (!tab.win.isPrivate) store.visit(url, wc.getTitle());
      upd();
    });
    wc.on('did-navigate-in-page', (_e, url, isMain) => { if (isMain) { tab.url = url; upd(); tab.win.applySponsor(tab); } });
    wc.on('audio-state-changed', (e) => { tab.audible = e.audible; if (e.audible) tab.hasVideo = tab.hasVideo || true; upd(); });
    wc.on('did-fail-load', (_e, code, desc, url, isMain) => {
      if (!isMain || code === -3 || url.startsWith('creative:')) return;
      const r = ERRORS[String(code)] || `${desc} (${code})`;
      wc.loadURL(`creative://fehler/?u=${encodeURIComponent(url)}&r=${encodeURIComponent(r)}`).catch(() => {});
    });
    wc.on('render-process-gone', () => { tab.crashed = true; tab.loading = false; upd(); });
    wc.on('preload-error', (_e, file, err) => console.error('Browser: Preload-Fehler', file, err && err.message));
    wc.on('enter-html-full-screen', () => tab.win.setFullscreen(true));
    wc.on('leave-html-full-screen', () => tab.win.setFullscreen(false));
    wc.on('found-in-page', (_e, r) => { tab.win.send('find-result', { active: r.activeMatchOrdinal, total: r.matches }); });
    wc.on('zoom-changed', (_e, dir) => tab.win.zoom(dir === 'in' ? 1 : -1, tab));
    wc.on('before-input-event', (e, input) => { if (tab.win.shortcut(input, tab)) e.preventDefault(); });
    wc.on('context-menu', (_e, params) => tab.win.contextMenu(tab, params));
    const ftpNavigation = (e, url) => { if (FTP_LINK.test(url || '') && openFtpLink(url)) e.preventDefault(); };
    wc.on('will-navigate', (e, url) => ftpNavigation(e, e.url || url));
    wc.on('will-frame-navigate', (e) => ftpNavigation(e, e.url));
    wc.on('focus', () => { if (tab.win.overlay) tab.win.send('close-overlays'); });
    wc.setWindowOpenHandler((details) => {
      if (FTP_LINK.test(details.url) && openFtpLink(details.url)) return { action: 'deny' };
      // Anmelde-Fenster (window.open mit Größe) bleiben echte Fenster, damit window.opener funktioniert
      if (details.disposition === 'new-window') {
        return { action: 'allow', overrideBrowserWindowOptions: { autoHideMenuBar: true, width: 520, height: 680 } };
      }
      if (details.disposition === 'other' || details.disposition === 'save-to-disk') return { action: 'deny' };
      if (tab.win.appMode) {
        // Web-App (Claude, WhatsApp …): Dateien aus der App bleiben in der App. Blob-/Data-Adressen
        // gibt es nur in dieser Sitzung – im normalen Browser wären sie leer, der Download-Knopf
        // „reagierte nicht“. Adressen derselben Seite (z. B. claude.ai/api/…/download) brauchen die
        // Anmeldung der App: kleines App-Fenster; wird daraus ein Download, schließt es sich wieder.
        if (/^(blob|data):/i.test(details.url)) {
          wc.downloadURL(details.url);
          return { action: 'deny' };
        }
        if (sameSite(details.url, wc.getURL())) {
          return { action: 'allow', overrideBrowserWindowOptions: { autoHideMenuBar: true, width: 900, height: 700 } };
        }
        openInBrowser(details.url);     // fremde Links öffnen im normalen Browser
        return { action: 'deny' };
      }
      const background = details.disposition === 'background-tab';
      return {
        action: 'allow',
        createWindow: (options) => {
          const t = tab.win.addTab(details.url, { background, webContents: options.webContents });
          return t.wc;
        },
      };
    });
  }

  // Tab aus einem anderen Fenster übernehmen (Tab herausgezogen)
  adoptTab(tab) {
    tab.win = this;
    this.tabs.push(tab);
    this.win.contentView.addChildView(tab.view, 0);
    if (this.extOn() && !tab.sleeping) extensions.moveTab(tab.wc, this.win);
    this.activate(tab);
  }

  // Tab aus der Leiste gezogen: eigenes Fenster. KWin öffnet es auf dem Bildschirm mit dem Mauszeiger.
  tearOff(tab) {
    if (!tab || this.tabs.length < 2) return null;
    if (tab.sleeping) this.wake(tab);
    const i = this.tabs.indexOf(tab);
    this.tabs.splice(i, 1);
    try { this.win.contentView.removeChildView(tab.view); } catch (_) { /* schon entfernt */ }
    if (this.active === tab) this.activate(this.tabs[Math.min(i, this.tabs.length - 1)]);
    else this.pushState();
    const w = new Win({ isPrivate: this.isPrivate, ses: this.ses, adopt: tab });
    if (!this.isPrivate) saveSession();
    return w;
  }

  // Lauter als 100 %: Ton von Video/Audio über einen Verstärker (Web Audio) leiten
  async setBoost(tab, factor) {
    if (!tab || tab.wc.isDestroyed()) return 0;
    tab.boost = Math.max(1, Math.min(6, Number(factor) || 1));
    this.pushState();
    return this.applyBoost(tab);
  }

  async applyBoost(tab) {
    if (!tab || tab.wc.isDestroyed() || (tab.boost <= 1 && !tab.boosted)) return 0;
    tab.boosted = true;
    try {
      const n = await tab.wc.executeJavaScriptInIsolatedWorld(BOOST_WORLD, [{ code: boostScript(tab.boost) }]);
      return n || 0;
    } catch (_) { return 0; }
  }

  destroyTab(tab) {
    if (!tab.sleeping) {
      try { this.win.contentView.removeChildView(tab.view); } catch (_) { /* Fenster schon zu */ }
    }
    if (this.extOn()) extensions.removeTab(tab.wc);
    if (!tab.wc.isDestroyed()) (tab.wc.close ? tab.wc.close() : tab.wc.destroy());
  }

  // Gehören die Tabs dieses Fensters zur Sitzung mit Erweiterungen?
  extOn() { return !!(extensions && extensions.available && this.ses === extensions.ses && !this.appMode); }

  // ---- Tabs schlafen legen: lange nicht benutzte Tabs geben ihren Speicher frei ----------------
  sleepTab(tab) {
    if (!tab || tab.sleeping || tab === this.active || tab.audible || tab.loading || tab.url.startsWith(START_URL)) return false;
    if (tab.wc.isDestroyed()) return false;
    tab.url = tab.wc.getURL() || tab.url;
    tab.sleeping = true;
    try { this.win.contentView.removeChildView(tab.view); } catch (_) { /* schon weg */ }
    if (this.extOn()) extensions.removeTab(tab.wc);
    tab.wc.close ? tab.wc.close() : tab.wc.destroy();
    this.pushState();
    return true;
  }

  wake(tab) {
    if (!tab || !tab.sleeping) return tab;
    const view = new WebContentsView({ webPreferences: { session: this.ses, sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: true } });
    view.setBackgroundColor(look.light ? '#ffffff' : '#12151b');
    tab.view = view;
    tab.wc = view.webContents;
    tab.sleeping = false;
    tab.crashed = false;
    this.win.contentView.addChildView(view, 0);
    view.setVisible(false);
    this.wire(tab);
    if (this.extOn()) extensions.addTab(tab.wc, this.win);
    tab.wc.loadURL(tab.url).catch(() => {});
    return tab;
  }

  checkSleep() {
    if (!store.settings.sleepTabs) return;
    const limit = Math.max(5, Number(store.settings.sleepMinutes) || 30) * 60000;
    const now = Date.now();
    for (const t of this.tabs) if (t !== this.active && now - (t.lastActive || now) > limit) this.sleepTab(t);
  }

  // ---- Dunkelmodus für Webseiten (nur Seiten ohne eigenes dunkles Aussehen) --------------------
  async applyDark(tab) {
    if (!tab || tab.sleeping || tab.wc.isDestroyed()) return;
    const url = tab.wc.getURL();
    const want = store.settings.darkPages && /^https?:/.test(url) && !(store.settings.darkSkip || []).includes(siteOf(url));
    if (!want) {
      if (tab.darkKey) { try { await tab.wc.removeInsertedCSS(tab.darkKey); } catch (_) { /* neu geladen */ } tab.darkKey = null; }
      return;
    }
    if (tab.darkKey) return;
    try {
      if (await tab.wc.executeJavaScript(tools.IS_LIGHT_SCRIPT)) tab.darkKey = await tab.wc.insertCSS(tools.DARK_CSS);
    } catch (_) { /* Seite noch nicht bereit */ }
  }

  // ---- SponsorBlock: gesponserte Abschnitte in YouTube-Videos überspringen ---------------------
  async applySponsor(tab) {
    if (!store.settings.sponsorblock || !tab || tab.sleeping || tab.wc.isDestroyed()) return;
    const id = tools.youtubeId(tab.wc.getURL());
    if (!id) return;
    try {
      let segs = sponsorCache.get(id);
      if (!segs) { segs = await tools.sponsorSegments(net, id); sponsorCache.set(id, segs); }
      if (!segs.length || tab.wc.isDestroyed()) return;
      await tab.wc.executeJavaScriptInIsolatedWorld(SB_WORLD, [{ code: tools.sponsorScript(id, segs) }]);
    } catch (e) { console.error('SponsorBlock:', e.message); }
  }

  // ---- Leseansicht ---------------------------------------------------------------------------------
  async reader(tab) {
    if (!tab || tab.wc.isDestroyed()) return;
    let art = null;
    try { art = await tab.wc.executeJavaScript(tools.READER_EXTRACT); } catch (_) { /* geht nicht */ }
    if (!art) { this.send('toast', T('Für diese Seite gibt es keine Leseansicht.')); return; }
    const id = String(nextReaderId++);
    readerPages.set(id, tools.readerPage(art, look));
    if (readerPages.size > 20) readerPages.delete(readerPages.keys().next().value);
    this.addTab(`creative://lesen/${id}`);
  }

  async fullShot(tab) {
    if (!tab || tab.wc.isDestroyed()) return;
    try {
      const file = await tools.fullPageShot(tab.wc, path.join(app.getPath('pictures'), 'Bildschirmfotos'));
      this.send('toast', T('Ganze Seite gespeichert: Bilder › Bildschirmfotos › {v0}', { v0: path.basename(file) }));
      if (Notification.isSupported() && !SELFTEST) {
        const n = new Notification({ title: T('Ganze Seite als Bild gespeichert'), body: path.basename(file), silent: true });
        n.on('click', () => shell.showItemInFolder(file));
        n.show();
      }
      return file;
    } catch (e) { this.send('toast', T('Seitenfoto ging nicht: {message}', { message: e.message })); return null; }
  }

  async pip(tab) {
    if (!tab || tab.wc.isDestroyed()) return '';
    try { return await tab.wc.executeJavaScript(tools.PIP_SCRIPT, true); } catch (_) { return 'fehler'; }
  }

  // ---- Passwort speichern? -----------------------------------------------------------------------
  askPassword(origin, user, pass) {
    if (this.isPrivate || !store.settings.passwords || !passwords.needsAsk(origin, user, pass)) return;
    const id = nextPromptId++;
    const update = passwords.users(origin).includes(user);
    this.pwPrompts = this.pwPrompts || new Map();
    this.pwPrompts.set(id, { origin, user, pass });
    this.send('pw-offer', { id, site: origin.replace(/^https?:\/\/(www\.)?/, ''), user, update });
  }

  answerPassword(id, choice) {
    const p = this.pwPrompts && this.pwPrompts.get(id);
    if (!p) return;
    this.pwPrompts.delete(id);
    if (choice === 'save') passwords.store(p.origin, p.user, p.pass);
    else if (choice === 'never') passwords.never(p.origin);
  }

  activate(tab) {
    if (!tab) return;
    if (this.active && this.active !== tab && this.active.find) this.active.wc.stopFindInPage('clearSelection');
    if (this.active && this.active !== tab) this.active.lastActive = Date.now();
    if (tab.sleeping) this.wake(tab);
    tab.lastActive = Date.now();
    this.active = tab;
    if (this.extOn()) extensions.selectTab(tab.wc);
    this.layout();
    this.setTitle();
    this.pushState();
    if (tab.url.startsWith(START_URL)) this.send('focus-address');
    else tab.wc.focus();
  }

  setTitle() {
    const t = this.active ? (this.active.title || T('Neuer Tab')) : '';
    if (this.appMode) { this.win.setTitle(t); return; }
    this.win.setTitle(`${t} – ${this.isPrivate ? 'Privates Fenster' : 'Browser'}`);
  }

  closeTab(tab) {
    const i = this.tabs.indexOf(tab);
    if (i < 0) return;
    if (!this.isPrivate && tab.url && !tab.url.startsWith(START_URL)) {
      closedTabs.push(tab.url);
      if (closedTabs.length > 25) closedTabs.shift();
    }
    this.tabs.splice(i, 1);
    this.destroyTab(tab);
    if (!this.tabs.length) { this.win.close(); return; }
    if (this.active === tab) this.activate(this.tabs[Math.min(i, this.tabs.length - 1)]);
    else this.pushState();
    if (!this.isPrivate) saveSession();
  }

  moveTab(tab, index) {
    const i = this.tabs.indexOf(tab);
    if (i < 0) return;
    this.tabs.splice(i, 1);
    this.tabs.splice(Math.max(0, Math.min(index, this.tabs.length)), 0, tab);
    this.pushState();
  }

  tabById(id) { return this.tabs.find((t) => t.id === id); }

  setFullscreen(on) {
    this.fullscreen = on;
    this.win.setFullScreen(on);
    this.layout();
    this.pushState();
  }

  zoom(step, tab = this.active) {
    if (!tab) return;
    const level = step === 0 ? 0 : Math.max(-7, Math.min(9, tab.wc.getZoomLevel() + step));
    tab.wc.setZoomLevel(level);
    this.pushState();
  }

  // ---- Zustand an die Oberfläche ----
  pushState() {
    if (this.pushTimer) return;
    this.pushTimer = setTimeout(() => {
      this.pushTimer = null;
      const a = this.active;
      const wc = a && !a.wc.isDestroyed() ? a.wc : null;
      this.send('state', {
        look,
        private: this.isPrivate,
        fullscreen: this.fullscreen,
        tabs: this.tabs.map((t) => ({ id: t.id, title: t.title || displayUrl(t.url) || T('Neuer Tab'),
          favicon: t.favicon, loading: t.loading, audible: t.audible, muted: t.wc.isDestroyed() ? false : t.wc.isAudioMuted(),
          crashed: t.crashed, start: t.url.startsWith(START_URL), sleeping: !!t.sleeping })),
        active: a ? {
          id: a.id, url: displayUrl(a.url), start: a.url.startsWith(START_URL),
          canBack: wc ? wc.navigationHistory.canGoBack() : false,
          canForward: wc ? wc.navigationHistory.canGoForward() : false,
          loading: a.loading, secure: a.url.startsWith('https://'),
          zoom: wc ? Math.round(100 * 1.2 ** wc.getZoomLevel()) : 100,
          bookmarked: store.isBookmarked(a.url),
          boost: a.boost || 1, audible: a.audible, hasVideo: !!a.hasVideo,
          web: /^https?:/.test(a.url), site: siteOf(a.url),
          darkSkipped: (store.settings.darkSkip || []).includes(siteOf(a.url)),
        } : null,
        bookmarks: store.data.bookmarks,
        settings: { engine: store.settings.engine, bookmarksBar: store.settings.bookmarksBar,
          restoreSession: store.settings.restoreSession,
          sleepTabs: !!store.settings.sleepTabs, darkPages: !!store.settings.darkPages,
          sponsorblock: !!store.settings.sponsorblock, passwords: store.settings.passwords !== false,
          importDone: !!store.settings.importDone },
        extensions: this.extOn() ? { list: extensions.list(), store: STORE_URL } : null,
        engines: Object.entries(ENGINES).map(([id, e]) => ({ id, name: e.name })),
        downloads: downloads.filter((d) => this.isPrivate || !d.private).slice(0, 30).map((d) => ({
          id: d.id, name: d.name, received: d.received, total: d.total, state: d.state, paused: d.paused })),
      });
    }, 16);
  }

  // ---- Rückfragen (Berechtigungen) ----
  askPermission(origin, permission, details, done) {
    const id = nextPromptId++;
    this.prompts.set(id, done);
    let label = PERMISSION_NAMES[permission] || permission;
    if (permission === 'media' && details.mediaTypes) {
      const t = details.mediaTypes;
      if (t.includes('video') && !t.includes('audio')) label = T('Deine Kamera');
      else if (t.includes('audio') && !t.includes('video')) label = T('Dein Mikrofon');
    }
    this.send('permission', { id, origin: origin.replace(/^https?:\/\//, ''), label });
  }

  answerPermission(id, allow, remember) {
    const done = this.prompts.get(id);
    if (done) { this.prompts.delete(id); done(allow, remember); }
  }

  // ---- Rechtsklick-Menü (in der Oberfläche gezeichnet) ----
  contextMenu(tab, p) {
    const items = [];
    const add = (id, label, enabled = true) => items.push({ id, label, enabled });
    const sep = () => { if (items.length && items[items.length - 1].id !== '-') items.push({ id: '-' }); };
    if (p.misspelledWord && p.dictionarySuggestions.length) {
      p.dictionarySuggestions.slice(0, 4).forEach((s) => add(`spell:${s}`, s));
      add('learn', T('Zum Wörterbuch hinzufügen'));
      sep();
    }
    if (p.linkURL) {
      add('link-tab', T('Link in neuem Tab öffnen'));
      add('link-window', T('Link in neuem Fenster öffnen'));
      if (!this.isPrivate) add('link-private', T('Link in privatem Fenster öffnen'));
      add('link-copy', 'Link-Adresse kopieren');
      sep();
    }
    if (p.mediaType === 'image' && p.srcURL) {
      add('img-tab', T('Bild in neuem Tab öffnen'));
      add('img-save', T('Bild speichern'));
      add('img-copy', T('Bild kopieren'));
      add('img-copy-url', 'Bildadresse kopieren');
      sep();
    }
    if (p.mediaType === 'video') {
      add('pip', T('Bild im Bild'));
      if (p.srcURL && !p.srcURL.startsWith('blob:')) add('video-save', 'Video speichern');
      sep();
    }
    if (p.isEditable) {
      add('cut', T('Ausschneiden'), p.editFlags.canCut);
      add('copy', T('Kopieren'), p.editFlags.canCopy);
      add('paste', T('Einfügen'), p.editFlags.canPaste);
      add('select-all', 'Alles markieren');
      sep();
    } else if (p.selectionText) {
      add('copy', T('Kopieren'));
      const s = p.selectionText.trim().replace(/\s+/g, ' ');
      add('search', `Mit ${store.engine().name} suchen: „${s.length > 24 ? `${s.slice(0, 24)}…` : s}“`);
      add('translate-text', T('Auswahl übersetzen'));
      sep();
    }
    if (!p.linkURL && p.mediaType === 'none' && !p.isEditable && !p.selectionText) {
      add('back', T('Zurück'), tab.wc.navigationHistory.canGoBack());
      add('forward', T('Vorwärts'), tab.wc.navigationHistory.canGoForward());
      add('reload', T('Neu laden'));
      sep();
      if (/^https?:/.test(tab.url)) {
        add('reader', 'Leseansicht');
        add('translate', T('Seite übersetzen'));
        add('fullshot', T('Ganze Seite als Bild speichern'));
        sep();
      }
      add('save-page', T('Seite speichern'));
      add('print', T('Drucken …'));
      sep();
    }
    // Einträge der Chrome-Erweiterungen
    const extItems = this.extOn() ? flattenItems(extensions.contextItems(tab.wc, p)) : [];
    extItems.forEach((it, i) => add(`ext:${i}`, it.label, it.enabled));
    if (extItems.length) sep();
    add('inspect', 'Untersuchen');
    this.menuParams = { tab, p, extItems };
    this.send('context-menu', { x: p.x, y: p.y + (this.fullscreen ? 0 : this.chromeH), items });
  }

  contextAction(id) {
    const m = this.menuParams;
    if (!m || m.tab.wc.isDestroyed()) return;
    const { tab, p } = m;
    const wc = tab.wc;
    if (id.startsWith('spell:')) return wc.replaceMisspelling(id.slice(6));
    if (id.startsWith('ext:')) { const it = (m.extItems || [])[Number(id.slice(4))]; if (it) it.run(); return; }
    switch (id) {
      case 'learn': return this.ses.addWordToSpellCheckerDictionary(p.misspelledWord);
      case 'link-tab': return this.addTab(p.linkURL, { background: true });
      case 'link-window': return new Win({ isPrivate: this.isPrivate, urls: [p.linkURL] });
      case 'link-private': return new Win({ isPrivate: true, urls: [p.linkURL] });
      case 'link-copy': return clipboard.writeText(p.linkURL);
      case 'img-tab': return this.addTab(p.srcURL, { background: true });
      case 'img-save': case 'video-save': return wc.downloadURL(p.srcURL);
      case 'img-copy': return wc.copyImageAt(p.x, p.y);
      case 'img-copy-url': return clipboard.writeText(p.srcURL);
      case 'cut': return wc.cut();
      case 'copy': return wc.copy();
      case 'paste': return wc.paste();
      case 'select-all': return wc.selectAll();
      case 'search': return this.addTab(toUrl(p.selectionText), {});
      case 'translate-text': return this.addTab(tools.translateTextUrl(p.selectionText.trim()), {});
      case 'translate': return this.addTab(tools.translatePageUrl(wc.getURL()), {});
      case 'reader': return this.reader(tab);
      case 'fullshot': return this.fullShot(tab);
      case 'pip': return this.pip(tab);
      case 'back': return wc.navigationHistory.goBack();
      case 'forward': return wc.navigationHistory.goForward();
      case 'reload': return wc.reload();
      case 'save-page': return wc.downloadURL(wc.getURL());
      case 'print': return wc.print();
      case 'inspect': return wc.inspectElement(p.x, p.y);
      default: return undefined;
    }
  }

  // ---- Tastenkürzel (in Seite und Oberfläche) ----
  shortcut(input, tab) {
    if (input.type !== 'keyDown') return false;
    // Bearbeiten (Kopieren/Einfügen …) ausdrücklich ausführen – ohne Programm-Menü (Menüleiste ist aus)
    // kamen Strg+C/V/X/A in der Adressleiste nicht an. Gilt für Leiste und Webseite.
    {
      const kb = input.key.length === 1 ? input.key.toLowerCase() : input.key;
      if ((input.control || input.meta) && !input.alt) {
        const wcb = tab ? tab.wc : this.ui.webContents;
        const tun = (fn) => { fn(); return true; };
        if (kb === 'c' && !input.shift) return tun(() => wcb.copy());
        if (kb === 'x' && !input.shift) return tun(() => wcb.cut());
        if (kb === 'v') return tun(() => (input.shift ? wcb.pasteAndMatchStyle() : wcb.paste()));
        if (kb === 'a' && !input.shift) return tun(() => wcb.selectAll());
        if (kb === 'z') return tun(() => (input.shift ? wcb.redo() : wcb.undo()));
        if (kb === 'y' && !input.shift) return tun(() => wcb.redo());
      }
      if (input.shift && !input.control && !input.alt && kb === 'Insert') {
        (tab ? tab.wc : this.ui.webContents).paste();
        return true;
      }
    }
    if (this.appMode) {
      const k1 = input.key.length === 1 ? input.key.toLowerCase() : input.key;
      const c1 = input.control || input.meta;
      const a1 = this.active;
      const run1 = (fn) => { fn(); return true; };
      if (c1 && (k1 === '+' || k1 === '=')) return run1(() => this.zoom(1));
      if (c1 && k1 === '-') return run1(() => this.zoom(-1));
      if (c1 && k1 === '0') return run1(() => this.zoom(0));
      if (c1 && k1 === 'f') return run1(() => this.send('find-open'));
      if ((c1 && k1 === 'r') || k1 === 'F5') return run1(() => a1 && a1.wc.reload());
      if (input.alt && k1 === 'ArrowLeft') return run1(() => a1 && a1.wc.navigationHistory.goBack());
      if (input.alt && k1 === 'ArrowRight') return run1(() => a1 && a1.wc.navigationHistory.goForward());
      if (k1 === 'F12') return run1(() => a1 && a1.wc.toggleDevTools());
      if (k1 === 'F11') return run1(() => this.setFullscreen(!this.fullscreen));
      return false;
    }
    const k = input.key.length === 1 ? input.key.toLowerCase() : input.key;
    const c = input.control || input.meta;
    const run = (fn) => { fn(); return true; };
    const a = this.active;
    if (c && input.shift) {
      if (k === 't') return run(() => this.reopen());
      if (k === 'n') return run(() => new Win({ isPrivate: true }));
      if (k === 'b') return run(() => this.command('toggle-bookmarks-bar'));
      if (k === 'i') return run(() => a && a.wc.toggleDevTools());
      if (k === 'r') return run(() => a && a.wc.reloadIgnoringCache());
      if (k === 'Tab') return run(() => this.cycle(-1));
      return false;
    }
    if (c && !input.alt) {
      if (k === 't') return run(() => this.addTab());
      if (k === 'n') return run(() => new Win({}));
      if (k === 'w') return run(() => a && this.closeTab(a));
      if (k === 'l') return run(() => this.send('focus-address'));
      if (k === 'r') return run(() => a && a.wc.reload());
      if (k === 'f') return run(() => this.send('find-open'));
      if (k === 'p') return run(() => a && a.wc.print());
      if (k === 'd') return run(() => this.command('toggle-bookmark'));
      if (k === 'j') return run(() => this.send('open-downloads'));
      if (k === 'Tab' || k === 'PageDown') return run(() => this.cycle(1));
      if (k === 'PageUp') return run(() => this.cycle(-1));
      if (k === '+' || k === '=') return run(() => this.zoom(1));
      if (k === '-') return run(() => this.zoom(-1));
      if (k === '0') return run(() => this.zoom(0));
      if (/^[1-8]$/.test(k)) return run(() => this.activate(this.tabs[Number(k) - 1]));
      if (k === '9') return run(() => this.activate(this.tabs[this.tabs.length - 1]));
      return false;
    }
    if (input.alt && !c) {
      if (k === 'ArrowLeft') return run(() => a && a.wc.navigationHistory.goBack());
      if (k === 'ArrowRight') return run(() => a && a.wc.navigationHistory.goForward());
      if (k === 'Home') return run(() => a && a.wc.loadURL(START_URL));
      if (k === 'd') return run(() => this.send('focus-address'));
      return false;
    }
    if (k === 'F5') return run(() => a && (input.shift ? a.wc.reloadIgnoringCache() : a.wc.reload()));
    if (k === 'F6') return run(() => this.send('focus-address'));
    if (k === 'F11') return run(() => this.setFullscreen(!this.fullscreen));
    if (k === 'F12') return run(() => a && a.wc.toggleDevTools());
    if (k === 'Escape' && tab && tab.loading) { tab.wc.stop(); return false; }
    return false;
  }

  cycle(dir) {
    if (!this.tabs.length) return;
    const i = this.tabs.indexOf(this.active);
    this.activate(this.tabs[(i + dir + this.tabs.length) % this.tabs.length]);
  }

  reopen() {
    const u = closedTabs.pop();
    if (u) this.addTab(u);
  }

  // ---- Befehle aus der Oberfläche ----
  command(cmd, arg1, arg2) {
    const a = this.active;
    const wc = a && !a.wc.isDestroyed() ? a.wc : null;
    switch (cmd) {
      case 'chrome-height': this.chromeH = Math.max(0, Math.round(arg1)); this.layout(); break;
      case 'overlay': this.overlay = !!arg1; this.layout(); if (!arg1 && wc && !wc.getURL().startsWith(START_URL)) wc.focus(); break;
      case 'new-tab': this.addTab(arg1 ? toUrl(arg1) : START_URL); break;
      case 'close-tab': this.closeTab(this.tabById(arg1)); break;
      case 'activate': this.activate(this.tabById(arg1)); break;
      case 'move-tab': this.moveTab(this.tabById(arg1), arg2); break;
      case 'mute-tab': { const t = this.tabById(arg1); if (t && !t.sleeping) { t.wc.setAudioMuted(!t.wc.isAudioMuted()); this.pushState(); } break; }
      case 'duplicate-tab': { const t = this.tabById(arg1); if (t) this.addTab(t.sleeping ? t.url : t.wc.getURL(), { background: true }); break; }
      case 'reload-tab': { const t = this.tabById(arg1); if (t) { if (t.sleeping) this.wake(t); else t.wc.reload(); } break; }
      case 'close-others': this.tabs.filter((t) => t.id !== arg1).forEach((t) => this.closeTab(t)); break;
      case 'navigate': if (wc) { wc.loadURL(toUrl(arg1)).catch(() => {}); wc.focus(); } break;
      case 'open-url': if (wc) wc.loadURL(arg1).catch(() => {}); break;
      case 'open-url-tab': this.addTab(arg1, { background: !!arg2 }); break;
      case 'back': if (wc) wc.navigationHistory.goBack(); break;
      case 'forward': if (wc) wc.navigationHistory.goForward(); break;
      case 'reload': if (wc) wc.reload(); break;
      case 'stop': if (wc) wc.stop(); break;
      case 'home': if (wc) wc.loadURL(START_URL); break;
      case 'toggle-bookmark': if (wc && /^https?:/.test(wc.getURL())) { store.toggleBookmark(wc.getURL(), a.title, a.favicon); broadcast(); } break;
      case 'remove-bookmark': store.removeBookmark(arg1); broadcast(); break;
      case 'rename-bookmark': store.renameBookmark(arg1, arg2); broadcast(); break;
      case 'move-bookmark': store.moveBookmark(arg1, arg2); broadcast(); break;
      case 'toggle-bookmarks-bar': store.settings.bookmarksBar = !store.settings.bookmarksBar; store.save(); broadcast(); break;
      case 'engine': if (ENGINES[arg1]) { store.settings.engine = arg1; store.settings.engineChosen = true; store.save(); broadcast(); } break;
      case 'restore-session': store.settings.restoreSession = !!arg1; store.save(); broadcast(); break;
      case 'clear-history': store.clearHistory(); this.ses.clearCache(); break;
      case 'clear-all': store.clearHistory(); this.ses.clearCache(); this.ses.clearStorageData(); break;
      case 'find': if (wc) {
        const again = a.find === arg1;   // gleicher Text: weitersuchen, neuer Text: neue Suche
        a.find = arg1 || null;
        if (arg1) wc.findInPage(arg1, { findNext: !again, forward: arg2 !== false });
        else wc.stopFindInPage('clearSelection');
      } break;
      case 'find-next': if (wc && a.find) wc.findInPage(a.find, { findNext: false, forward: arg1 !== false }); break;
      case 'find-stop': if (wc) { a.find = null; wc.stopFindInPage('clearSelection'); wc.focus(); } break;
      case 'zoom': this.zoom(arg1); break;
      case 'boost': this.setBoost(a, arg1); break;
      case 'tear-off': this.tearOff(this.tabById(arg1)); break;
      case 'ext-store': this.addTab(STORE_URL); break;
      case 'ext-options': {
        const e = this.extOn() && extensions.list().find((x) => x.id === arg1);
        if (e && e.options) this.addTab(e.options);
        break;
      }
      case 'ext-remove': if (this.extOn()) extensions.remove(String(arg1)).then(() => broadcast()); break;
      case 'new-window': new Win({}); break;
      case 'new-private': new Win({ isPrivate: true }); break;
      case 'devtools': if (wc) wc.toggleDevTools(); break;
      case 'print': if (wc) wc.print(); break;
      case 'fullscreen': this.setFullscreen(!this.fullscreen); break;
      case 'context-action': this.contextAction(arg1); break;
      case 'permission': this.answerPermission(arg1, arg2.allow, arg2.remember); break;
      case 'download-open': { const d = downloads.find((x) => x.id === arg1); if (d) shell.openPath(d.path); break; }
      case 'download-show': { const d = downloads.find((x) => x.id === arg1); if (d) shell.showItemInFolder(d.path); break; }
      case 'download-cancel': { const d = downloads.find((x) => x.id === arg1); if (d && d.state === 'progressing') d.item.cancel(); break; }
      case 'download-pause': { const d = downloads.find((x) => x.id === arg1); if (d && d.state === 'progressing') { if (d.item.isPaused()) d.item.resume(); else d.item.pause(); } break; }
      case 'downloads-clear': for (let i = downloads.length - 1; i >= 0; i -= 1) if (downloads[i].state !== 'progressing') downloads.splice(i, 1); broadcast(); break;
      case 'downloads-folder': shell.openPath(downloadDir()); break;
      case 'quit': app.quit(); break;
      case 'pip': this.pip(a); break;
      case 'reader': this.reader(a); break;
      case 'translate': if (wc && /^https?:/.test(wc.getURL())) this.addTab(tools.translatePageUrl(wc.getURL())); break;
      case 'fullshot': this.fullShot(a); break;
      case 'sleep-tab': this.sleepTab(this.tabById(arg1)); break;
      case 'set-setting': {
        const BOOL = ['sleepTabs', 'darkPages', 'sponsorblock', 'passwords'];
        if (BOOL.includes(arg1)) {
          store.settings[arg1] = !!arg2; store.save();
          if (arg1 === 'darkPages') for (const w of windows) for (const t of w.tabs) w.applyDark(t);
          broadcast();
        }
        break;
      }
      case 'dark-site': if (a && /^https?:/.test(a.url)) {
        const site = siteOf(a.url);
        const list = (store.settings.darkSkip || []).filter((x) => x !== site);
        if (arg1) list.push(site);          // arg1 = true: auf dieser Seite aus
        store.settings.darkSkip = list; store.save();
        for (const w of windows) for (const t of w.tabs) w.applyDark(t);
        broadcast();
      } break;
      case 'pw-answer': this.answerPassword(arg1, arg2); break;
      case 'pw-remove': passwords.remove(arg1, arg2); broadcast(); break;
      case 'pw-copy': { const v = passwords.reveal(arg1, arg2); if (v != null) { clipboard.writeText(v); setTimeout(() => Promise.resolve(clipboard.readText()).then((t) => { if (t === v) clipboard.clear(); }), 30000); } break; }
      case 'pw-never-remove': passwords.removeNever(arg1); broadcast(); break;
      case 'bm-folder': store.setBookmarkFolder(arg1, arg2); broadcast(); break;
      case 'folder-rename': store.renameFolder(arg1, arg2); broadcast(); break;
      case 'folder-dissolve': store.dissolveFolder(arg1); broadcast(); break;
      case 'import-dismiss': store.settings.importDone = true; store.save(); broadcast(); break;
      default: break;
    }
  }
}

// sftp://-, ftps://- und ftp://-Links (z. B. „Schnell verbinden“ im Gibeon Server Center) öffnet
// direkt das FTP-Programm. Über xdg-open landeten sie bei KDE im Dateimanager (KIO kennt sftp://)
// oder bei Chromiums Rückfrage für fremde Programme – und es passierte nichts.
const FTP_LINK = /^(s?ftp|ftps):\/\//i;
function openFtpLink(url) {
  if (process.env.GIBEON_KINDERKONTO) return true;
  // will-navigate und will-frame-navigate melden denselben Klick – nur einmal öffnen
  const now = Date.now();
  if (openFtpLink.last === url && now - openFtpLink.at < 2000) return true;
  openFtpLink.last = url; openFtpLink.at = now;
  const { spawn } = require('child_process');
  // Server-Links öffnet „Dateien“ (Geräte › Server) – das eigene FTP-Programm gibt es nicht mehr
  const exe = ['/usr/bin/creative-files'].find((f) => fs.existsSync(f));
  if (!exe) return false;
  try { spawn(exe, [url], { detached: true, stdio: 'ignore', env: { ...process.env } }).unref(); return true; } catch (_) { return false; }
}

function openInBrowser(url) {
  // Kinderkonto: aus YouTube Kids & Co. führt kein Weg in den normalen Browser
  if (process.env.GIBEON_KINDERKONTO) return;
  // eigener Prozess: der normale Browser (übernimmt die Adresse, falls er schon läuft)
  const { spawn } = require('child_process');
  try {
    const exe = fs.existsSync('/usr/bin/creative-browser') ? '/usr/bin/creative-browser' : process.execPath;
    spawn(exe, [url], { detached: true, stdio: 'ignore', env: { ...process.env } }).unref();
  } catch (_) { shell.openExternal(url); }
}

function saveSession() {
  if (!store) return;
  store.data.session = [...windows].filter((w) => !w.isPrivate && w.tabs.length).map((w) => ({
    urls: w.tabs.map((t) => (t.wc.isDestroyed() ? t.url : t.wc.getURL() || t.url)).filter((u) => u && !u.startsWith('creative://fehler')),
    active: Math.max(0, w.tabs.indexOf(w.active)),
  }));
  store.save();
}

// ---- IPC ----------------------------------------------------------------------------------------
ipcMain.on('cmd', (e, cmd, a1, a2) => {
  const w = windowOf(e.sender);
  if (w) w.command(cmd, a1, a2);
});
// Preload fragt beim Seitenstart synchron: Videowerbung hier überspringen?
ipcMain.handle('suggest', (_e, text) => store.suggest(text));
// Seite fragt nach einem Passkey: mit Passwort weiter oder USB-Sicherheitsschlüssel (preload-passkey.js)
const passkeyWahl = new Map();   // pro Seite und Sitzung merken, damit nicht jedes Mal gefragt wird
ipcMain.handle('passkey-frage', async (_e, art, host) => {
  host = String(host || '');
  if (passkeyWahl.has(host)) return passkeyWahl.get(host);
  const fenster = BaseWindow.getFocusedWindow() || undefined;
  const { response } = await dialog.showMessageBox(fenster, {
    type: 'info',
    title: T('Passkey'),
    message: art === 'anlegen' ? T('Diese Seite möchte einen Passkey anlegen.') : T('Diese Seite möchte dich mit einem Passkey anmelden.'),
    detail: T('Passkeys vom Handy oder aus einem Passwortmanager gehen im Gibeon Browser noch nicht. Melde dich mit deinem Passwort an – die Seite zeigt dir gleich ihre anderen Anmeldewege. Mit einem USB-Sicherheitsschlüssel geht es auch.'),
    buttons: [T('Mit Passwort anmelden'), T('USB-Sicherheitsschlüssel verwenden')],
    defaultId: 0, cancelId: 0, noLink: true,
  });
  const wahl = response === 1 ? 'schluessel' : 'passwort';
  passkeyWahl.set(host, wahl);
  return wahl;
});
// Passwörter: Ursprung immer aus dem Absender-Rahmen, nie aus den Angaben der Seite
const senderOrigin = (e) => Passwords.origin((e.senderFrame && e.senderFrame.url) || e.sender.getURL());
const isUi = (e) => [...windows].some((w) => w.ui.webContents === e.sender);
ipcMain.handle('pw-users', (e) => (store.settings.passwords !== false && passwords ? passwords.users(senderOrigin(e)) : []));
ipcMain.handle('pw-reveal', (e, _o, user) => (store.settings.passwords !== false && passwords ? passwords.reveal(senderOrigin(e), String(user || '')) : null));
ipcMain.on('pw-offer', (e, d) => {
  const w = windowOf(e.sender);
  const origin = senderOrigin(e);
  if (w && origin && d && typeof d.pass === 'string') w.askPassword(origin, String(d.user || '').slice(0, 200), d.pass.slice(0, 500));
});
// Nur die Browser-Oberfläche darf Passwortliste und Import abrufen
ipcMain.handle('ui-call', async (e, name, a1) => {
  if (!isUi(e)) return null;
  if (name === 'passwords-list') return passwords.list();
  if (name === 'import-sources') return importer.findSources().map(({ id, name: n, kind }) => ({ id, name: n, kind }));
  if (name === 'import-run') {
    const src = importer.findSources().find((x) => x.id === a1);
    if (!src) return { error: 'Nicht gefunden' };
    try {
      const n = store.addImported(importer.readSource(src));
      broadcast();
      return { count: n, name: src.name };
    } catch (err) { return { error: err.message }; }
  }
  return null;
});

// ---- Start ----------------------------------------------------------------------------------------
const single = SELFTEST ? true : app.requestSingleInstanceLock();
if (!single) {
  console.log('Browser läuft schon – der Auftrag geht an das offene Fenster.');
  app.quit();
} else {
  app.on('second-instance', (_e, argv) => {
    if (APP_URL) { const w = [...windows][0]; if (w) { if (w.win.isMinimized()) w.win.restore(); w.win.focus(); } return; }
    const urls = argv.slice(1).filter((x) => /^(https?|file|creative):/i.test(x));
    const w = [...windows].find((x) => !x.isPrivate);
    if (argv.includes('--privat')) new Win({ isPrivate: true, urls });
    else if (w && urls.length) { urls.forEach((u) => w.addTab(u)); w.win.focus(); }
    else if (w && !argv.includes('--neues-fenster')) { w.addTab(); w.win.focus(); }
    else new Win({ urls });
  });

  app.whenReady().then(() => {
    // keine Menüleiste (File/Edit/View/Window) – alle Tastenkürzel erledigt der Browser selbst
    Menu.setApplicationMenu(null);
    store = new Store(app.getPath('userData'));
    passwords = new Passwords(app.getPath('userData'), safeStorage);
    setLook(readLook());
    watchLook();
    app.userAgentFallback = cleanUserAgent(app.userAgentFallback);
    if (SELFTEST) { require('./selftest').run({ Win, windows, store, START_URL, arg, setLook, lookFor, getExtensions: () => extensions, downloads, getPasswords: () => passwords }); return; }
    if (APP_URL) { new Win({ urls: [APP_URL], appMode: true }); return; }
    const urls = process.argv.slice(1).filter((x) => /^(https?|file|creative):/i.test(x));
    if (process.argv.includes('--privat')) { new Win({ isPrivate: true, urls }); return; }
    const saved = store.settings.restoreSession ? store.data.session.filter((s) => s.urls && s.urls.length) : [];
    if (saved.length) {
      saved.forEach((s, i) => new Win({ urls: i === 0 ? [...s.urls, ...urls] : s.urls, active: i === 0 && urls.length ? s.urls.length : s.active }));
    } else {
      new Win({ urls });
    }
  });

  app.on('before-quit', () => { if (!APP_URL) saveSession(); if (store) store.save(true); });
  app.on('window-all-closed', () => { if (store) store.save(true); app.quit(); });
  app.on('web-contents-created', (_e, wc) => {
    // Anmelde-Popups (eigene Fenster): saubere Kennung, Links daraus als Tab
    wc.setUserAgent(cleanUserAgent(wc.getUserAgent()));
  });
}
