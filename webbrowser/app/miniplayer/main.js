'use strict';
// Mini-Player – YouTube-Video oder Twitch-Stream klein auf dem Schreibtisch.
// Läuft mit der Electron-Laufzeit des Browsers (Chromium mit H.264 – Twitch braucht das; das
// eingebaute Qt-WebEngine von Fedora kann es nicht, das Bild blieb schwarz).
// Dieses Fenster ist nur die Videofläche: Kopf, Link-Feld und Schließen zeichnet die Shell als Widget-Karte
// (mit Ziehen auf andere Monitore wie bei allen Widgets) und lässt KWin das Fenster genau über die Karte
// legen – unter allen Fenstern, nicht in Taskleiste/Fensterwechsel. Den Link schreibt die Karte nach
// miniplayer.json; das Fenster lädt ihn sofort. Ein/aus: „Widgets“ (desktopExtras › miniplayerEnabled).
// Start: creative-miniplayer [Link]   (lädt über main.js mit --miniplayer)

const path = require('path');
const fs = require('fs');
const os = require('os');
const { execFile } = require('child_process');
const { app, BrowserWindow, ipcMain, shell } = require('electron');
const { quelle, einbettung, HERKUNFT } = require('./quelle');

const SELFTEST = (process.argv.find((a) => a.startsWith('--creative-selftest=')) || '').split('=').slice(1).join('=');
const BREITE = 498;     // wie MINI_W/MINI_H in shell/creative_shell/widget_extras.py
const HOEHE = 280;

app.setName('Mini-Player');
if (typeof app.setDesktopName === 'function') app.setDesktopName('creative-miniplayer.desktop');
process.env.CHROME_DESKTOP = 'creative-miniplayer.desktop';
app.setPath('userData', path.join(app.getPath('appData'), 'creative-browser', 'apps', 'miniplayer'));
app.commandLine.appendSwitch('ozone-platform-hint', 'auto');
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
process.on('uncaughtException', (e) => console.error('Mini-Player – Fehler:', e && e.stack || e));

const konfig = () => path.join(process.env.XDG_CONFIG_HOME || path.join(os.homedir(), '.config'), 'creative-os');
const einstellungenDatei = () => path.join(konfig(), 'miniplayer.json');
const shellDatei = () => path.join(konfig(), 'shell.json');

function leseJson(datei) {
  try { const d = JSON.parse(fs.readFileSync(datei, 'utf8')); return d && typeof d === 'object' ? d : {}; } catch (_) { return {}; }
}
function speichere(d) {
  try {
    fs.mkdirSync(konfig(), { recursive: true });
    fs.writeFileSync(einstellungenDatei() + '.neu', JSON.stringify(d, null, 1));
    fs.renameSync(einstellungenDatei() + '.neu', einstellungenDatei());
  } catch (_) { /* egal */ }
}
let einstellungen = leseJson(einstellungenDatei());

const widgetAn = () => !!((leseJson(shellDatei()).desktopExtras || {}).miniplayerEnabled);

// Der Shell sagen, dass das Fenster da ist – die Karte legt es dann an ihren Platz
function shellBescheid() {
  execFile('gdbus', ['call', '--session', '--dest', 'org.creativeos.Shell', '--object-path', '/Shell',
    '--method', 'org.creativeos.Shell.miniPlayerReady'], { timeout: 3000 }, () => {});
}

const SEITE = fs.readFileSync(path.join(__dirname, 'player.html'), 'utf8');

let win = null;
function oeffnen() {
  win = new BrowserWindow({
    width: BREITE, height: HOEHE,
    resizable: false, maximizable: false, minimizable: false, fullscreenable: true,
    frame: false, transparent: true, backgroundColor: '#00000000', hasShadow: false,
    skipTaskbar: true, title: 'Mini-Player', show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true, sandbox: true, nodeIntegration: false,
      autoplayPolicy: 'no-user-gesture-required',
    },
  });
  win.setMenuBarVisibility(false);
  // Die Seite bekommt die Gibeon-Webseite als Adresse: YouTube verlangt einen Referer, Twitch einen
  // „parent“, der zur obersten Seite passt
  win.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(SEITE), { baseURLForDataURL: HERKUNFT });
  win.once('ready-to-show', () => {
    win.showInactive();
    setTimeout(shellBescheid, 300);
    setTimeout(shellBescheid, 2000);   // falls KWin das Fenster erst später kennt
  });
  // Links aus dem Player (z. B. „Auf YouTube ansehen“) im Browser öffnen, nicht im Widget
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//.test(url)) shell.openExternal(url);
    return { action: 'deny' };
  });
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith('data:')) e.preventDefault(); });
  win.on('closed', () => { win = null; });
}

function aktuell() {
  const q = quelle(String(einstellungen.zuletzt || ''));
  return q ? { url: einbettung(q) } : null;
}
ipcMain.handle('mp:start', () => {
  if (startLink && startLink !== einstellungen.zuletzt) { einstellungen.zuletzt = startLink; speichere(einstellungen); }
  return aktuell();
});
ipcMain.on('mp:vollbild', (_e, an) => { if (win) win.setFullScreen(!!an); });

const startLink = process.argv.slice(1).find((a) => !a.startsWith('-') && quelle(a)) || '';

if (SELFTEST) {
  app.whenReady().then(() => { oeffnen(); require('./selftest.js')(SELFTEST, win); });
} else if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.whenReady().then(() => {
    if (!widgetAn()) { app.quit(); return; }
    oeffnen();
    // Ausgeschaltet (Widgets) → beenden
    fs.watchFile(shellDatei(), { interval: 2000 }, () => { if (!widgetAn()) app.quit(); });
    // Neuer Link aus der Widget-Karte → sofort laden
    fs.watchFile(einstellungenDatei(), { interval: 1000 }, () => {
      const neu = leseJson(einstellungenDatei());
      if (neu.zuletzt !== einstellungen.zuletzt) {
        einstellungen = neu;
        if (win) win.webContents.send('mp:laden', aktuell());
      }
    });
  });
  app.on('second-instance', () => { if (win) { win.showInactive(); shellBescheid(); } });
  app.on('window-all-closed', () => app.quit());
}
