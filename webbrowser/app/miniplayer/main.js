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
const { app, BrowserWindow, WebContentsView, ipcMain, shell } = require('electron');
const { quelle, einbettung, chatAdresse, HERKUNFT } = require('./quelle');

const SELFTEST = (process.argv.find((a) => a.startsWith('--creative-selftest=')) || '').split('=').slice(1).join('=');
const BREITE = 498;     // wie MINI_W/MINI_H in shell/creative_shell/widget_extras.py
const HOEHE = 280;
const CHAT_ABSTAND = 8;  // wie CHAT_GAP/CHAT_H in widget_extras.py: Chat unter dem Video
const CHAT_HOEHE = 300;
const CHAT_SITZUNG = 'persist:miniplayer-chat';   // Anmeldung bei Twitch/YouTube bleibt erhalten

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

// Chat-Fenster brauchen eine Browser-Kennung ohne „Electron“, sonst lehnt Twitch die Anmeldung ab
const browserKennung = (ua) => String(ua || '').replace(/\s(Electron|Mini-Player|creative-browser)\/\S+/g, '');

let win = null;
let chat = null;
let chatLink = '';
let vollbild = false;

function chatSoll() {
  const q = quelle(String(einstellungen.zuletzt || ''));
  return einstellungen.chat !== false && q ? chatAdresse(q) : '';
}

function chatOeffnen() {
  chat = new WebContentsView({
    webPreferences: { partition: CHAT_SITZUNG, contextIsolation: true, sandbox: true, nodeIntegration: false },
  });
  const wc = chat.webContents;
  wc.setUserAgent(browserKennung(wc.getUserAgent()));
  if (typeof chat.setBorderRadius === 'function') chat.setBorderRadius(12);
  chat.setBackgroundColor('#18181b');
  // „Anmelden“ öffnet bei Twitch/YouTube ein eigenes Fenster – in derselben Sitzung, damit man im
  // Chat danach angemeldet ist. Andere Links öffnet der Browser.
  wc.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\/([a-z0-9-]+\.)*(twitch\.tv|youtube\.com|google\.com|accounts\.google\.[a-z.]+)\//i.test(url)) {
      return { action: 'allow', overrideBrowserWindowOptions: {
        width: 520, height: 720, autoHideMenuBar: true, title: 'Anmelden',
        webPreferences: { partition: CHAT_SITZUNG, contextIsolation: true, sandbox: true } } };
    }
    if (/^https:\/\//.test(url)) shell.openExternal(url);
    return { action: 'deny' };
  });
  wc.on('did-create-window', (neu) => {
    neu.webContents.setUserAgent(browserKennung(neu.webContents.getUserAgent()));
    // Nach der Anmeldung den Chat neu laden, damit er die Anmeldung kennt
    neu.on('closed', () => { if (chat && chatLink) chat.webContents.loadURL(chatLink); });
  });
  // Cookie-/Werbe-Abfrage (Twitch, YouTube/Google): passt nicht in die kleine Chat-Karte, die Knöpfe
  // liegen außerhalb. Dann öffnet sich der Chat einmal groß in derselben Sitzung – dort wählt man selbst,
  // danach lädt der Chat neu und die Abfrage ist weg.
  wc.on('did-finish-load', () => { zustimmungPruefen(wc, 0); });
  win.contentView.addChildView(chat);
}

// Erkennt eine sichtbare Einwilligungs-Abfrage im Chat (Knopftexte bzw. Twitch-/Google-Kennungen)
const ZUSTIMMUNG_JS = `(() => {
  const sichtbar = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  if ([...document.querySelectorAll('[data-a-target*="consent"],[class*="consent-banner"],[class*="ConsentBanner"],form[action*="consent"]')].some(sichtbar)) return true;
  const wort = /^(alle\s+)?(akzeptieren|annehmen|zustimmen|ablehnen|alle ablehnen|accept( all)?|reject( all)?|agree|einstellungen verwalten|manage (options|preferences))$/i;
  return [...document.querySelectorAll('button,[role=button]')].some((b) => sichtbar(b) && wort.test((b.innerText || '').trim()));
})()`;
let zustimmungOffen = null;
const zustimmungGefragt = new Set();

function zustimmungPruefen(wc, versuch) {
  if (!chat || wc.isDestroyed() || zustimmungOffen) return;
  wc.executeJavaScript(ZUSTIMMUNG_JS, true).then((da) => {
    if (da) zustimmungFenster();
    else if (versuch < 6) setTimeout(() => zustimmungPruefen(wc, versuch + 1), 1500);  // Abfrage kommt oft verzögert
  }).catch(() => {});
}

function zustimmungFenster() {
  if (!chatLink || zustimmungOffen || zustimmungGefragt.has(chatLink)) return;
  zustimmungGefragt.add(chatLink);       // pro Kanal einmal – kein Fenster-Pingpong, wenn man nur schließt
  const istTwitch = /twitch\.tv/i.test(chatLink);
  zustimmungOffen = new BrowserWindow({
    width: 560, height: 760, autoHideMenuBar: true,
    title: istTwitch ? 'Twitch – Cookies und Werbung' : 'YouTube – Cookies',
    webPreferences: { partition: CHAT_SITZUNG, contextIsolation: true, sandbox: true, nodeIntegration: false },
  });
  const zw = zustimmungOffen.webContents;
  zw.setUserAgent(browserKennung(zw.getUserAgent()));
  zw.setWindowOpenHandler(({ url }) => { if (/^https:\/\//.test(url)) shell.openExternal(url); return { action: 'deny' }; });
  zustimmungOffen.loadURL(chatLink);
  // Nach der Wahl verschwindet die Abfrage – dann schließt das Fenster von selbst
  const nachsehen = setInterval(() => {
    if (!zustimmungOffen || zw.isDestroyed()) return clearInterval(nachsehen);
    zw.executeJavaScript(ZUSTIMMUNG_JS, true).then((da) => {
      if (!da && zustimmungOffen && zw.getURL().startsWith('https://')) {
        zustimmungOffen.__ok = (zustimmungOffen.__ok || 0) + 1;
        if (zustimmungOffen.__ok >= 2 && zustimmungOffen.__gesehen) zustimmungOffen.close();
      } else if (da && zustimmungOffen) zustimmungOffen.__gesehen = true;
    }).catch(() => {});
  }, 1000);
  zustimmungOffen.on('closed', () => {
    clearInterval(nachsehen);
    zustimmungOffen = null;
    if (chat && chatLink) chat.webContents.loadURL(chatLink);
  });
}

// Video oben, Chat darunter – oder nur Video (kein Chat, Vollbild)
function anordnen() {
  if (!win) return;
  const link = vollbild ? '' : chatSoll();
  let [w, h] = win.getContentSize();
  // Das Fenster ist nicht in der Größe ziehbar – Chat ein/aus ändert die Höhe hier (KWin legt es dann
  // an die Stelle der Karte)
  const soll = HOEHE + (chatSoll() ? CHAT_ABSTAND + CHAT_HOEHE : 0);
  if (!vollbild && h !== soll) { win.setContentSize(BREITE, soll); w = BREITE; h = soll; }
  if (link && !chat) chatOeffnen();
  if (chat) {
    chat.setVisible(!!link);
    if (link) {
      chat.setBounds({ x: 0, y: HOEHE + CHAT_ABSTAND, width: w, height: Math.max(0, h - HOEHE - CHAT_ABSTAND) });
      if (link !== chatLink) { chatLink = link; chat.webContents.loadURL(link); }
    }
  }
  win.webContents.send('mp:chat', !!link);
}

function oeffnen() {
  win = new BrowserWindow({
    width: BREITE, height: HOEHE + (chatSoll() ? CHAT_ABSTAND + CHAT_HOEHE : 0),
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
  win.on('closed', () => { win = null; chat = null; });
  win.on('resize', anordnen);
  win.webContents.on('did-finish-load', anordnen);
}

function aktuell() {
  const q = quelle(String(einstellungen.zuletzt || ''));
  return q ? { url: einbettung(q) } : null;
}
ipcMain.handle('mp:start', () => {
  if (startLink && startLink !== einstellungen.zuletzt) { einstellungen.zuletzt = startLink; speichere(einstellungen); }
  return aktuell();
});
ipcMain.on('mp:vollbild', (_e, an) => {
  vollbild = !!an;
  if (win) win.setFullScreen(vollbild);
  anordnen();
});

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
      const anderer = neu.zuletzt !== einstellungen.zuletzt;
      einstellungen = neu;
      if (anderer && win) win.webContents.send('mp:laden', aktuell());
      anordnen();             // anderer Kanal oder Chat ein/aus
    });
  });
  app.on('second-instance', () => { if (win) { win.showInactive(); shellBescheid(); } });
  app.on('window-all-closed', () => app.quit());
}
