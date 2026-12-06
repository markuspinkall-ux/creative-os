'use strict';
// Chrome-Erweiterungen im Browser: aus dem Chrome Web Store installieren, Knöpfe in der Leiste,
// Kontextmenü-Einträge. Grundlage sind electron-chrome-extensions und electron-chrome-web-store
// (beide MIT, Samuel Maddock). Nur im normalen Browserfenster – nicht privat, nicht in Web-Apps.
const path = require('path');
const { T, attach: attachI18n } = require('./i18n');
const fs = require('fs');
const { dialog, BaseWindow } = require('electron');

const STORE_URL = 'https://chromewebstore.google.com/category/extensions?hl=de';

let lib = null;
function load() {
  if (lib !== null) return lib;
  try {
    lib = {
      ...require('electron-chrome-extensions'),
      ...require('electron-chrome-web-store'),
    };
  } catch (e) {
    console.error('Browser: Erweiterungen nicht verfügbar:', e.message);
    lib = false;
  }
  return lib;
}

class Extensions {
  // hooks: createTab(details) → [webContents, BaseWindow], selectTab(wc), removeTab(wc),
  //        createWindow(details) → BaseWindow, removeWindow(BaseWindow), changed()
  constructor(ses, userData, hooks) {
    this.ses = ses;
    this.hooks = hooks;
    this.path = path.join(userData, 'Extensions');
    this.ext = null;
    this.quiet = false;
    this.ready = Promise.resolve(false);
    const L = load();
    if (!L) return;
    try {
      this.ext = new L.ElectronChromeExtensions({
        session: ses,
        createTab: async (details) => hooks.createTab(details),
        selectTab: (wc) => { if (!this.quiet) hooks.selectTab(wc); },
        // Die Bibliothek ruft die Haken auch auf, wenn wir selbst Tabs melden (quiet) – dann nichts tun
        removeTab: (wc) => { if (!this.quiet) hooks.removeTab(wc); },
        createWindow: async (details) => hooks.createWindow(details),
        removeWindow: (win) => hooks.removeWindow(win),
      });
      L.ElectronChromeExtensions.handleCRXProtocol(ses);
    } catch (e) {
      console.error('Browser: Erweiterungen:', e.message);
      this.ext = null;
      return;
    }
    const api = ses.extensions || ses;
    for (const ev of ['extension-loaded', 'extension-unloaded']) api.on(ev, () => hooks.changed());
    fs.mkdirSync(this.path, { recursive: true });
    this.ready = L.installChromeWebStore({
      session: ses,
      extensionsPath: this.path,
      autoUpdate: true,
      beforeInstall: (d) => this.confirm(d),
    }).then(() => true, (e) => { console.error('Browser: Chrome Web Store:', e.message); return false; });
  }

  get available() { return !!this.ext; }

  async confirm(d) {
    const perms = [...(d.manifest.permissions || []), ...(d.manifest.host_permissions || [])]
      .filter((p) => typeof p === 'string');
    const all = perms.some((p) => p === '<all_urls>' || /^\*:\/\/\*\//.test(p) || /^https?:\/\/\*\//.test(p));
    const win = d.browserWindow || BaseWindow.getFocusedWindow() || undefined;
    const opts = {
      type: 'question',
      buttons: [T('Hinzufügen'), T('Abbrechen')],
      defaultId: 0,
      cancelId: 1,
      title: T('Erweiterung hinzufügen'),
      message: T('„{localizedName}“ hinzufügen?', { localizedName: d.localizedName }),
      detail: (all ? 'Die Erweiterung darf alle Webseiten lesen und ändern, die du besuchst.\n\n' : '')
        + T('Erweiterungen kommen von fremden Anbietern. Füge nur Erweiterungen hinzu, denen du vertraust.'),
      icon: d.icon && !d.icon.isEmpty() ? d.icon : undefined,
    };
    const r = win ? await dialog.showMessageBox(win, opts) : await dialog.showMessageBox(opts);
    return { action: r.response === 0 ? 'allow' : 'deny' };
  }

  // Für die Oberfläche: installierte Erweiterungen
  list() {
    if (!this.ext) return [];
    const api = this.ses.extensions || this.ses;
    return api.getAllExtensions().map((e) => {
      const m = e.manifest || {};
      const opt = m.options_page || (m.options_ui && m.options_ui.page) || '';
      let name = e.name;
      if (/^__MSG_/.test(name || '')) name = m.short_name && !/^__MSG_/.test(m.short_name) ? m.short_name : e.id;
      return { id: e.id, name, version: e.version, options: opt ? `chrome-extension://${e.id}/${opt.replace(/^\//, '')}` : '' };
    }).sort((a, b) => a.name.localeCompare(b.name, 'de'));
  }

  async remove(id) {
    const L = load();
    if (!L || !this.ext) return false;
    try {
      await L.uninstallExtension(id, { session: this.ses, extensionsPath: this.path });
      return true;
    } catch (e) {
      console.error('Browser: Erweiterung entfernen:', e.message);
      return false;
    }
  }

  // Eigene Meldungen an die Bibliothek: deren Rückrufe (Tab wählen/schließen) gelten dann nicht
  safe(fn) {
    if (!this.ext) return;
    const was = this.quiet;
    this.quiet = true;
    try { fn(this.ext); } catch (_) { /* Tab gehört zu einer anderen Sitzung oder ist schon zu */ } finally { this.quiet = was; }
  }

  addTab(wc, win) { this.safe((x) => x.addTab(wc, win)); }
  selectTab(wc) { this.safe((x) => x.selectTab(wc)); }
  removeTab(wc) { this.safe((x) => { if (!wc.isDestroyed()) x.removeTab(wc); }); }
  // Tab wandert in ein anderes Fenster
  moveTab(wc, win) { this.removeTab(wc); this.addTab(wc, win); }

  contextItems(wc, params) {
    if (!this.ext) return [];
    try { return this.ext.getContextMenuItems(wc, params) || []; } catch (_) { return []; }
  }
}

// Menüeinträge der Erweiterungen flach machen (die Oberfläche zeichnet ein eigenes Menü)
function flattenItems(items, prefix = '') {
  const out = [];
  for (const it of items) {
    if (!it || it.visible === false || it.type === 'separator') continue;
    const label = `${prefix}${String(it.label || '').replace(/&&/g, '&')}`;
    const sub = it.submenu && (it.submenu.items || it.submenu);
    if (Array.isArray(sub) && sub.length) out.push(...flattenItems(sub, `${label} › `));
    else if (label) out.push({ label, enabled: it.enabled !== false, run: () => it.click && it.click() });
  }
  return out;
}

module.exports = { Extensions, flattenItems, STORE_URL };
