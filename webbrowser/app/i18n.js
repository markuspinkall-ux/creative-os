'use strict';
// Sprache der Browser-Apps (Browser, WhatsApp, Discord): Deutsch oder Englisch wie die Sitzung
// (Systemsteuerung › System › Sprache). Katalog und Übersetzer kommen aus /usr/share/gibeon/i18n –
// derselbe Katalog wie für die übrigen Gibeon-Programme.
const fs = require('fs');
const path = require('path');

const DIRS = ['/usr/share/gibeon/i18n', path.join(__dirname, '..', '..', 'i18n')];

function lang() {
  for (const name of ['GIBEON_LANG', 'LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG']) {
    const v = process.env[name] || '';
    if (!v || v === 'C' || v === 'POSIX' || v.startsWith('C.')) continue;
    return v.split(':')[0].slice(0, 2).toLowerCase() === 'de' ? 'de' : 'en';
  }
  return 'de';
}

function find(file) {
  for (const dir of DIRS) {
    const p = path.join(dir, file);
    if (fs.existsSync(p)) return p;
  }
  return null;
}

const LANG = lang();
let catalog = null;
let dom = null;
let domSource = '';
try {
  const domFile = find('gibeon-i18n-dom.js');
  if (domFile) {
    domSource = fs.readFileSync(domFile, 'utf8');
    dom = require(domFile);
  }
  if (LANG !== 'de') {
    const cat = find(`${LANG}.json`);
    if (cat) catalog = JSON.parse(fs.readFileSync(cat, 'utf8'));
  }
  if (dom && catalog) dom.start(catalog, LANG);       // Hauptprozess: nur Nachschlagen, kein DOM
} catch (e) {
  console.error('Browser: Übersetzungen nicht geladen:', e.message);
}

function T(text, values) {
  if (dom) return dom.T(text, values);
  return values ? text.replace(/\{(\w+)\}/g, (m, k) => (k in values ? String(values[k]) : m)) : text;
}

// Eigene Oberflächen (Leiste, Einstellungen): Übersetzer in die Seite legen – er übersetzt auch alles,
// was die Seite später selbst einfügt. Nie für fremde Webseiten verwenden.
function attach(webContents) {
  if (!catalog || !domSource) return;
  const code = `${domSource}\n;window.GibeonI18n.start(${JSON.stringify(catalog)}, ${JSON.stringify(LANG)});`;
  webContents.on('dom-ready', () => { webContents.executeJavaScript(code, true).catch(() => {}); });
}

// Für eigene Seiten, die als HTML ausgeliefert werden (Startseite): Übersetzer als <script>.
function scriptTag() {
  if (!catalog || !domSource) return '';
  const code = `${domSource}\n;window.GibeonI18n.start(${JSON.stringify(catalog)}, ${JSON.stringify(LANG)});`;
  return `<script>${code.replace(/<\/script/gi, '<\\/script')}</script>`;
}

module.exports = { T, attach, scriptTag, lang: LANG };
