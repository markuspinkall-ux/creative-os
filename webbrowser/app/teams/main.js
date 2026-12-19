'use strict';
// Teams – das echte Microsoft Teams (Web) in einem eigenen Fenster von Gibeon OS.
// Innen läuft teams.microsoft.com (kein nachgebautes Protokoll – nur so klappen Anrufe mit allen
// Teams-Nutzern, Chats und Dateien zuverlässig); drumherum Gibeon OS: eigenes Fenster, Kamera und
// Mikrofon (auch Gibeon Kamera/Gibeon Mikrofon), Bildschirm teilen über das System (PipeWire/Portal),
// Benachrichtigungen mit Klick zum Fenster, Zähler an der Taskleiste, Hintergrundbetrieb mit
// Tray-Symbol, Dateien landen in „Downloads“, Teams-Links (Besprechungen) öffnen direkt hier.
// Start: gibeon-teams [--start-minimized] [Link]   (lädt über main.js mit --teams)

const path = require('path');
const { T } = require('../i18n');
const fs = require('fs');
const { execFile, execFileSync, spawn } = require('child_process');
const {
  app, BrowserWindow, Menu, Tray, Notification, nativeImage, nativeTheme, ipcMain, shell, clipboard, desktopCapturer,
} = require('electron');

const TEAMS_URL = process.env.GIBEON_TEAMS_URL || 'https://teams.microsoft.com/v2/';
const DESKTOP_ID = 'gibeon-teams';
const HIDDEN = process.argv.includes('--hidden') || process.argv.includes('--start-minimized');

app.setName('Teams');
if (typeof app.setDesktopName === 'function') app.setDesktopName(`${DESKTOP_ID}.desktop`);
process.env.CHROME_DESKTOP = `${DESKTOP_ID}.desktop`;
app.setPath('userData', process.env.GIBEON_TEAMS_DATA
  || path.join(app.getPath('appData'), 'creative-browser', 'apps', 'teams'));
try { fs.mkdirSync(app.getPath('userData'), { recursive: true }); } catch (_) { /* meldet die Sperre */ }
app.commandLine.appendSwitch('ozone-platform-hint', 'auto');
app.commandLine.appendSwitch('enable-wayland-ime');
// Bildschirm teilen unter Wayland über PipeWire und das Freigabe-Fenster des Systems
app.commandLine.appendSwitch('enable-features', 'WebRTCPipeWireCapturer');
process.on('uncaughtException', (e) => console.error('Teams – Fehler:', e && e.stack || e));
process.on('unhandledRejection', (e) => console.error('Teams – Fehler:', e && e.stack || e));

// ---- Einstellungen ---------------------------------------------------------------------------------
const DEFAULTS = { background: true, bounds: null };
const settingsFile = () => path.join(app.getPath('userData'), 'gibeon-teams.json');
function loadSettings() {
  try {
    const data = JSON.parse(fs.readFileSync(settingsFile(), 'utf8'));
    return { ...DEFAULTS, ...(data && typeof data === 'object' ? data : {}) };
  } catch (_) { return { ...DEFAULTS }; }
}
let settings = loadSettings();
function saveSettings() {
  try {
    const tmp = settingsFile() + '.tmp';
    fs.writeFileSync(tmp, JSON.stringify(settings, null, 2) + '\n', { mode: 0o600 });
    fs.renameSync(tmp, settingsFile());
  } catch (e) { console.error('Teams: Einstellungen nicht gespeichert:', e.message); }
}

const lookFile = () => path.join(process.env.XDG_CONFIG_HOME || path.join(app.getPath('home'), '.config'), 'creative-os', 'look.conf');
function lightLook() {
  try { return /^\s*design\s*=\s*porzellan/m.test(fs.readFileSync(lookFile(), 'utf8')); } catch (_) { return false; }
}

let win = null;
let tray = null;
let unread = 0;
let quitting = false;

const iconPath = () => {
  for (const p of [path.join(__dirname, 'icon.png'), '/usr/share/icons/hicolor/256x256/apps/gibeon-teams.png']) {
    if (fs.existsSync(p)) return p;
  }
  return '';
};

// Teams läuft nur in Chrome/Edge – also wie Chrome auftreten
function userAgent() {
  const major = process.versions.chrome.split('.')[0];
  return `Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${major}.0.0.0 Safari/537.36`;
}

// ---- Adressen --------------------------------------------------------------------------------------
// Microsoft-Seiten (Teams, Anmeldung, SharePoint/OneDrive für Dateien) bleiben im Fenster und dürfen
// Kamera, Mikrofon, Bildschirm und Benachrichtigungen. Alles andere öffnet der Browser.
const MS_HOSTS = ['microsoft.com', 'cloud.microsoft', 'microsoftonline.com', 'microsoft365.com', 'office.com', 'office.net',
  'office365.com', 'live.com', 'live.net', 'skype.com', 'sharepoint.com', 'onedrive.com', 'msauth.net', 'msftauth.net',
  'msauthimages.net', 'microsoftstream.com', 'teams.microsoft.us', 'gov.teams.microsoft.us', 'svc.ms', 'sfbassets.com'];
const isMicrosoft = (url) => {
  try {
    const u = new URL(url);
    if (u.protocol !== 'https:') return false;
    return MS_HOSTS.some((d) => u.hostname === d || u.hostname.endsWith('.' + d));
  } catch (_) { return false; }
};
// Teams-Link aus dem Aufruf: https://teams.microsoft.com/l/… oder msteams:/l/…
function linkFromArgs(argv) {
  for (const a of argv.slice(1)) {
    if (/^msteams:/i.test(a)) {
      const rest = a.replace(/^msteams:\/*/i, '/');
      return 'https://teams.microsoft.com' + rest;
    }
    if (/^https:\/\//i.test(a) && isMicrosoft(a)) return a;
  }
  return '';
}

// Zähler an der Taskleiste (Gibeon-Shell über D-Bus)
let badgeSent = -1;
function sendBadge(n) {
  if (n === badgeSent) return;
  badgeSent = n;
  execFile('gdbus', ['call', '--session', '--dest', 'org.creativeos.Shell', '--object-path', '/Shell',
    '--method', 'org.creativeos.Shell.setBadge', DESKTOP_ID, String(n)], { timeout: 4000 }, () => {});
}
// Teams-Titel: „(3) Chat | … | Microsoft Teams“ = 3 ungelesene
function unreadFromTitle(title) {
  const m = /^\((\d+)\)/.exec(title || '');
  return m ? Number(m[1]) : 0;
}
function setUnread(n) {
  n = Math.max(0, Math.min(9999, n | 0));
  if (n === unread) return;
  unread = n;
  sendBadge(n);
  updateTray();
}

function showWindow() {
  if (!win) return;
  if (win.isMinimized()) win.restore();
  win.show();
  win.focus();
}

function openExternal(url) {
  if (!/^https?:/i.test(url)) return;
  try {
    if (fs.existsSync('/usr/bin/creative-browser')) spawn('/usr/bin/creative-browser', [url], { detached: true, stdio: 'ignore' }).unref();
    else shell.openExternal(url);
  } catch (_) { shell.openExternal(url); }
}

function downloadDir() {
  try { return app.getPath('downloads'); } catch (_) { return path.join(app.getPath('home'), 'Downloads'); }
}
function freeName(dir, name) {
  const clean = (name || 'Datei').replace(/[/\\\0]/g, '_');
  const ext = path.extname(clean);
  const stem = clean.slice(0, clean.length - ext.length);
  let target = path.join(dir, clean);
  for (let i = 2; fs.existsSync(target); i++) target = path.join(dir, `${stem} (${i})${ext}`);
  return target;
}
function openFolder(file) {
  const dir = path.dirname(file);
  try {
    if (fs.existsSync('/usr/bin/creative-files')) spawn('/usr/bin/creative-files', [dir], { detached: true, stdio: 'ignore' }).unref();
    else shell.openPath(dir);
  } catch (_) { shell.openPath(dir); }
}

function prepareSession(ses) {
  ses.setUserAgent(userAgent());
  const allowed = new Set(['notifications', 'media', 'mediaKeySystem', 'clipboard-read', 'clipboard-sanitized-write',
    'fullscreen', 'display-capture', 'speaker-selection']);
  ses.setPermissionRequestHandler((wc, permission, cb, details) => cb(allowed.has(permission) && isMicrosoft(details.requestingUrl || wc.getURL())));
  ses.setPermissionCheckHandler((_wc, permission, origin) => allowed.has(permission) && isMicrosoft(origin));
  // Bildschirm teilen: unter Wayland fragt das System (Portal) selbst, was geteilt wird
  if (typeof ses.setDisplayMediaRequestHandler === 'function') {
    ses.setDisplayMediaRequestHandler((_req, cb) => {
      desktopCapturer.getSources({ types: ['screen', 'window'] }).then((sources) => {
        if (sources && sources.length) cb({ video: sources[0] });
        else cb({});
      }).catch(() => cb({}));
    });
  }
  // Dateien aus Chats: gleich in „Downloads“, mit Meldung zum Öffnen
  ses.on('will-download', (_e, item) => {
    const target = freeName(downloadDir(), item.getFilename());
    item.setSavePath(target);
    item.once('done', (_ev, state) => {
      if (state !== 'completed' || !Notification.isSupported()) return;
      const n = new Notification({ title: T('Datei gespeichert'), body: path.basename(target) + ' – ' + T('in „Downloads“'), icon: iconPath() || undefined });
      n.on('click', () => openFolder(target));
      n.show();
    });
  });
  try { ses.setSpellCheckerLanguages(['de-DE']); } catch (_) { /* ohne Wörterbuch */ }
}

function contextMenu(wc, p) {
  const items = [];
  if (p.misspelledWord) {
    for (const s of p.dictionarySuggestions.slice(0, 5)) items.push({ label: s, click: () => wc.replaceMisspelling(s) });
    items.push({ label: T('„{misspelledWord}“ ins Wörterbuch', { misspelledWord: p.misspelledWord }), click: () => wc.session.addWordToSpellCheckerDictionary(p.misspelledWord) });
    items.push({ type: 'separator' });
  }
  if (p.linkURL && /^https?:/i.test(p.linkURL)) {
    items.push({ label: T('Link im Browser öffnen'), click: () => openExternal(p.linkURL) });
    items.push({ label: T('Link kopieren'), click: () => clipboard.writeText(p.linkURL) });
    items.push({ type: 'separator' });
  }
  if (p.mediaType === 'image' && p.srcURL) {
    items.push({ label: T('Bild kopieren'), click: () => wc.copyImageAt(p.x, p.y) });
    items.push({ type: 'separator' });
  }
  const f = p.editFlags;
  if (p.isEditable) {
    items.push({ label: T('Ausschneiden'), role: 'cut', enabled: f.canCut });
    items.push({ label: T('Kopieren'), role: 'copy', enabled: f.canCopy });
    items.push({ label: T('Einfügen'), role: 'paste', enabled: f.canPaste });
  } else if (p.selectionText) {
    items.push({ label: T('Kopieren'), role: 'copy' });
  }
  if (items.length) Menu.buildFromTemplate(items).popup({ window: win });
}

function trayMenu() {
  return Menu.buildFromTemplate([
    { label: T('Teams öffnen'), click: showWindow },
    { label: T('Im Hintergrund weiterlaufen'), type: 'checkbox', checked: settings.background,
      click: (m) => { settings.background = m.checked; saveSettings(); } },
    { type: 'separator' },
    { label: T('Beenden'), click: () => { quitting = true; app.quit(); } },
  ]);
}
function updateTray() {
  if (!tray) return;
  tray.setToolTip(unread ? `Teams – ${unread} ${T('neu')}` : 'Teams');
  tray.setContextMenu(trayMenu());
}
function createTray() {
  if (tray) return;
  try {
    const icon = iconPath() ? nativeImage.createFromPath(iconPath()).resize({ width: 32, height: 32 }) : nativeImage.createEmpty();
    tray = new Tray(icon);
    tray.on('click', () => (win && win.isVisible() && win.isFocused() ? win.hide() : showWindow()));
    updateTray();
  } catch (e) { console.error('Tray nicht möglich:', e.message); }
}

ipcMain.on('teams:focus', showWindow);

function createWindow({ hidden, url }) {
  const b = settings.bounds;
  win = new BrowserWindow({
    width: b && b.width || 1320, height: b && b.height || 860, x: b ? b.x : undefined, y: b ? b.y : undefined,
    minWidth: 800, minHeight: 540, title: 'Teams', backgroundColor: lightLook() ? '#e9eef6' : '#12151b',
    icon: iconPath() || undefined, autoHideMenuBar: true, show: false,
    webPreferences: {
      preload: path.join(__dirname, 'teams-preload.js'), contextIsolation: true, sandbox: true, spellcheck: true,
      backgroundThrottling: false,      // Anrufe und Nachrichten laufen auch versteckt weiter
    },
  });
  win.setMenu(null);
  if (b && b.maximized) win.maximize();
  prepareSession(win.webContents.session);
  const wc = win.webContents;
  wc.on('page-title-updated', (e, title) => {
    e.preventDefault();
    setUnread(unreadFromTitle(title));
  });
  wc.on('context-menu', (_e, p) => contextMenu(wc, p));
  wc.setWindowOpenHandler(({ url: target }) => {
    if (isMicrosoft(target)) return { action: 'allow' };   // Anmeldung, Datei-Vorschau, Besprechung in eigenem Fenster
    openExternal(target);
    return { action: 'deny' };
  });
  // Anmelden kann über die Seite der eigenen Firma/Schule laufen (z. B. ADFS) – Navigation im
  // Fenster bleibt deshalb erlaubt; nur Microsoft bekommt aber Kamera, Mikrofon & Co.
  wc.on('render-process-gone', (_e, d) => {
    console.error('Teams-Seite beendet:', d.reason);
    if (!quitting && d.reason !== 'clean-exit') setTimeout(() => !quitting && win && win.reload(), 1500);
  });
  wc.on('before-input-event', (e, input) => {
    if (input.type !== 'keyDown') return;
    const ctrl = input.control || input.meta;
    if ((ctrl && input.key.toLowerCase() === 'r') || input.key === 'F5') { e.preventDefault(); wc.reload(); }
    if (ctrl && input.key === '0') { e.preventDefault(); wc.setZoomLevel(0); }
    if (ctrl && (input.key === '+' || input.key === '=')) { e.preventDefault(); wc.setZoomLevel(Math.min(4, wc.getZoomLevel() + 0.5)); }
    if (ctrl && input.key === '-') { e.preventDefault(); wc.setZoomLevel(Math.max(-3, wc.getZoomLevel() - 0.5)); }
    if (ctrl && input.key.toLowerCase() === 'q') { e.preventDefault(); quitting = true; app.quit(); }
  });
  const remember = () => {
    if (!win || win.isDestroyed() || win.isMinimized()) return;
    settings.bounds = { ...(win.isMaximized() ? (settings.bounds || {}) : win.getBounds()), maximized: win.isMaximized() };
  };
  win.on('resize', remember);
  win.on('move', remember);
  win.on('close', (e) => {
    remember();
    saveSettings();
    if (settings.background && !quitting) {
      e.preventDefault();
      win.hide();
    }
  });
  win.on('closed', () => { win = null; });
  win.once('ready-to-show', () => { if (!hidden) showWindow(); });
  if (!hidden) setTimeout(() => { if (win && !win.isDestroyed() && !win.isVisible()) showWindow(); }, 3000);
  wc.loadURL(url || TEAMS_URL, { userAgent: userAgent() });
  return win;
}

const single = app.requestSingleInstanceLock();
if (!single) {
  app.quit();
} else {
  app.on('second-instance', (_e, argv) => {
    const link = linkFromArgs(argv);
    if (link && win) win.webContents.loadURL(link, { userAgent: userAgent() });
    if (link || (!argv.includes('--hidden') && !argv.includes('--start-minimized'))) showWindow();
  });
  app.whenReady().then(() => {
    app.userAgentFallback = userAgent();
    nativeTheme.themeSource = lightLook() ? 'light' : 'dark';
    const link = linkFromArgs(process.argv);
    createWindow({ hidden: HIDDEN && !link, url: link });
    if (settings.background) createTray();
  });
  app.on('before-quit', () => {
    quitting = true;
    saveSettings();
    if (badgeSent > 0) {
      try {
        execFileSync('gdbus', ['call', '--session', '--dest', 'org.creativeos.Shell', '--object-path', '/Shell',
          '--method', 'org.creativeos.Shell.setBadge', DESKTOP_ID, '0'], { timeout: 1500, stdio: 'ignore' });
      } catch (_) { /* Shell nicht da */ }
    }
  });
  app.on('window-all-closed', () => { if (!settings.background || quitting) app.quit(); });
}

module.exports = { unreadFromTitle, isMicrosoft, linkFromArgs };
