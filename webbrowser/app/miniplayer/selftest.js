'use strict';
// Selbsttest (CI): electron --miniplayer --creative-selftest=<ordner>
// Prüft die Link-Erkennung und fotografiert den leeren Player.
const fs = require('fs');
const path = require('path');
const { app } = require('electron');
const { quelle, einbettung } = require('./quelle');

module.exports = (out, win) => {
  const fail = (msg) => { console.error('MINIPLAYER SELFTEST FEHLER:', msg); app.exit(1); };
  const yt = quelle('https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10');
  if (!yt || yt.video !== 'dQw4w9WgXcQ' || !einbettung(yt).startsWith('https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?')) return fail('YouTube');
  const tw = quelle('https://www.twitch.tv/Gronkh');
  if (!tw || tw.kanal !== 'gronkh' || !einbettung(tw).includes('parent=markuspinkall-ux.github.io')) return fail('Twitch');
  const { chatAdresse } = require('./quelle');
  if (chatAdresse(tw) !== 'https://www.twitch.tv/popout/gronkh/chat?popout=') return fail('Chat');
  if (quelle('javascript:alert(1)') || quelle('https://example.com/watch?v=dQw4w9WgXcQ')) return fail('unsicher');
  win.webContents.once('did-finish-load', () => setTimeout(async () => {
    try {
      const origin = await win.webContents.executeJavaScript('location.origin');
      if (origin !== 'https://markuspinkall-ux.github.io') return fail('Herkunft ' + origin);
      const [w, h] = win.getSize();
      if (win.isResizable() || w !== 498 || (h !== 280 && h !== 588)) return fail('Größe');
      const img = await win.webContents.capturePage();
      fs.mkdirSync(out, { recursive: true });
      fs.writeFileSync(path.join(out, 'miniplayer.png'), img.toPNG());
      console.log('MINIPLAYER SELFTEST OK');
      app.exit(0);
    } catch (e) { fail(e && e.stack || e); }
  }, 1500));
};
