'use strict';
// Mini-Player – YouTube-Video oder Twitch-Stream klein auf dem Schreibtisch.
// Läuft mit der Electron-Laufzeit des Browsers (Chromium mit H.264 – Twitch braucht das; das
// eingebaute Qt-WebEngine von Fedora kann es nicht, das Bild blieb schwarz).
// Wie die anderen Widgets: feste Größe, unter allen Fenstern, nicht in Taskleiste/Fensterwechsel.
// Ein- und ausgeschaltet wird er unter „Widgets“ (desktopExtras › miniplayerEnabled in shell.json);
// das Kreuz schaltet das Widget aus. Es läuft immer nur einer.
// Start: creative-miniplayer [Link]   (lädt über main.js mit --miniplayer)

const path = require('path');
const fs = require('fs');
const os = require('os');
const { execFile } = require('child_process');
const { app, BrowserWindow, ipcMain, shell } = require('electron');
const { quelle, einbettung, HERKUNFT } = require('./quelle');

const SELFTEST = (process.argv.find((a) => a.startsWith('--creative-selftest=')) || '').split('=').slice(1).join('=');
const BREITE = 540;
const HOEHE = 360;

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

function widgetAus() {
  // über die Shell (dann zeigt „Widgets“ es gleich), sonst direkt in shell.json
  execFile('gdbus', ['call', '--session', '--dest', 'org.creativeos.Shell', '--object-path', '/Shell',
    '--method', 'org.creativeos.Shell.setWidgetEnabled', 'miniplayer', 'false'], { timeout: 3000 }, (err) => {
    if (err) {
      try {
        const d = leseJson(shellDatei());
        d.desktopExtras = { ...(d.desktopExtras || {}), miniplayerEnabled: false };
        fs.writeFileSync(shellDatei(), JSON.stringify(d, null, 2));
      } catch (_) { /* egal */ }
    }
    app.quit();
  });
}

// KWin hält das Fenster auf dem Schreibtisch – unter allen Fenstern, nicht in Taskleiste und
// Fensterwechsel (unter Wayland darf ein Programm das nicht selbst)
function kwinWidget() {
  const code = `for (const w of workspace.windowList()) {
    if (w.pid !== ${process.pid} || !w.normalWindow) continue;
    w.keepAbove = false; w.keepBelow = true;
    w.skipTaskbar = true; w.skipSwitcher = true; w.skipPager = true;
}
`;
  const datei = path.join(os.tmpdir(), `gibeon-miniplayer-${process.pid}.js`);
  const name = `gibeon-miniplayer-${process.pid}`;
  const call = (args, cb) => execFile('gdbus', ['call', '--session', '--dest', 'org.kde.KWin', ...args], { timeout: 3000 }, cb);
  try { fs.writeFileSync(datei, code); } catch (_) { return; }
  call(['--object-path', '/Scripting', '--method', 'org.kde.kwin.Scripting.loadScript', datei, name], (err, out) => {
    const m = /\((\d+),?\)/.exec(out || '');
    const fertig = () => { try { fs.unlinkSync(datei); } catch (_) { /* egal */ } };
    if (err || !m) { fertig(); return; }
    call(['--object-path', `/Scripting/Script${m[1]}`, '--method', 'org.kde.kwin.Script.run'], () => {
      call(['--object-path', '/Scripting', '--method', 'org.kde.kwin.Scripting.unloadScript', name], fertig);
    });
  });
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
    win.show();
    setTimeout(kwinWidget, 300);
    setTimeout(kwinWidget, 1500);   // falls KWin das Fenster erst später kennt
  });
  // Links aus dem Player (z. B. „Auf YouTube ansehen“) im Browser öffnen, nicht im Widget
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//.test(url)) shell.openExternal(url);
    return { action: 'deny' };
  });
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith('data:')) e.preventDefault(); });
  win.on('closed', () => { win = null; });
}

ipcMain.handle('mp:start', () => ({ zuletzt: einstellungen.zuletzt || '', start: startLink }));
ipcMain.handle('mp:pruefen', (_e, text) => {
  const q = quelle(String(text || ''));
  if (!q) return null;
  einstellungen.zuletzt = String(text).trim().slice(0, 300);
  speichere(einstellungen);
  return { url: einbettung(q), titel: q.art === 'youtube' ? 'YouTube' : `Twitch · ${q.kanal || 'Video'}` };
});
ipcMain.on('mp:schliessen', () => widgetAus());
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
  });
  app.on('second-instance', () => { if (win) win.show(); });
  app.on('window-all-closed', () => app.quit());
}
