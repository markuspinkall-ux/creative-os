/* Gibeon OS – Übersetzung für Web-Oberflächen (Browser, Server Center, 3D Malen, Startseite …).
 *
 * Die Seiten sind auf Deutsch geschrieben. Dieses Skript übersetzt sichtbare Texte und die
 * Attribute title, placeholder, aria-label und alt – auch alles, was später per JavaScript
 * eingefügt wird (MutationObserver). Grundlage ist derselbe Katalog wie für Python/QML
 * (i18n/en.json: Deutsch → Englisch). Texte mit Zahlen, Pfaden oder „Namen“ werden wie bei
 * tr_auto() in Python als Muster gesucht: „3 Seiten“ → Katalog „{0} Seiten“.
 *
 * Einbinden:   GibeonI18n.start(katalog, sprache)    sprache: "de" | "en" | "" (= Browser-Sprache)
 * In Skripten: GibeonI18n.T("Deutscher Text", {name: wert})   – z. B. für alert()/confirm()
 * Nicht übersetzen: Element mit translate="no" oder Klasse „notranslate“ (z. B. Dateinamen).
 */
(function (root) {
  'use strict';
  var table = {};
  var active = false;
  var AUTO = /„[^“]*“|(?<![\w{])(?:\/[^\s,;)]+|\d+(?:[.,]\d+)?)/g;   // wie tr_auto() in gibeon_i18n.py
  var ATTRS = ['title', 'placeholder', 'aria-label', 'alt'];
  var SKIP_TAGS = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1, CODE: 1, PRE: 1, NOSCRIPT: 1 };

  function pickLang(lang) {
    var l = String(lang || (root.navigator && (root.navigator.language || '')) || '').toLowerCase();
    if (!l || l === 'c' || l.indexOf('de') === 0) return 'de';
    return 'en';
  }

  function format(text, values) {
    if (!values) return text;
    return text.replace(/\{(\w+)\}/g, function (m, k) {
      return Object.prototype.hasOwnProperty.call(values, k) ? String(values[k]) : m;
    });
  }

  // Ganzer Text oder Muster (Zahlen, Pfade, „Namen“ → {0}, {1} …)
  function lookup(text) {
    if (!active || !text) return null;
    var hit = table[text];
    if (hit) return hit;
    var parts = [];
    var key = text.replace(AUTO, function (m) { parts.push(m); return '{' + (parts.length - 1) + '}'; });
    if (!parts.length || !table[key]) return null;
    return table[key].replace(/\{(\d+)\}/g, function (m, i) { return parts[+i] !== undefined ? parts[+i] : m; });
  }

  function T(text, values) {
    var hit = lookup(text);
    return format(hit || text, values);
  }

  function skipped(el) {
    for (var e = el; e && e.nodeType === 1; e = e.parentNode) {
      if (SKIP_TAGS[e.tagName] || e.isContentEditable || e.getAttribute('translate') === 'no' ||
          (e.classList && e.classList.contains('notranslate'))) return true;
    }
    return false;
  }

  function doText(node) {
    var raw = node.nodeValue;
    if (!raw || !/[A-Za-zÄÖÜäöüß]{2}/.test(raw) || skipped(node.parentNode)) return;
    var lead = raw.match(/^\s*/)[0], tail = raw.match(/\s*$/)[0];
    var core = raw.slice(lead.length, raw.length - tail.length);
    var hit = lookup(core);
    if (hit && hit !== core) node.nodeValue = lead + hit + tail;
  }

  function doAttrs(el) {
    if (skipped(el)) return;
    for (var i = 0; i < ATTRS.length; i++) {
      var v = el.getAttribute && el.getAttribute(ATTRS[i]);
      if (v) {
        var hit = lookup(v.trim());
        if (hit && hit !== v) el.setAttribute(ATTRS[i], hit);
      }
    }
    if (el.tagName === 'INPUT' && /^(button|submit|reset)$/i.test(el.type) && el.value) {
      var h = lookup(el.value.trim());
      if (h) el.value = h;
    }
  }

  function walk(node) {
    if (!node) return;
    if (node.nodeType === 3) { doText(node); return; }
    if (node.nodeType !== 1 && node.nodeType !== 9 && node.nodeType !== 11) return;
    if (node.nodeType === 1) doAttrs(node);
    var tw = (node.ownerDocument || node).createTreeWalker(node, 5 /* ELEMENT | TEXT */, null);
    var n;
    while ((n = tw.nextNode())) {
      if (n.nodeType === 3) doText(n); else doAttrs(n);
    }
  }

  function start(catalog, lang) {
    if (pickLang(lang) === 'de' || !catalog) return false;
    table = catalog;
    active = true;
    var doc = root.document;
    if (!doc) return true;
    if (doc.title) { var t = lookup(doc.title); if (t) doc.title = t; }
    if (doc.documentElement) doc.documentElement.lang = 'en';
    var run = function () {
      walk(doc.documentElement);
      new root.MutationObserver(function (list) {
        for (var i = 0; i < list.length; i++) {
          var m = list[i];
          if (m.type === 'characterData') doText(m.target);
          else if (m.type === 'attributes') doAttrs(m.target);
          else for (var j = 0; j < m.addedNodes.length; j++) walk(m.addedNodes[j]);
        }
      }).observe(doc.documentElement, { childList: true, subtree: true, characterData: true,
                                        attributes: true, attributeFilter: ATTRS });
    };
    if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', run); else run();
    return true;
  }

  var api = { start: start, T: T, lookup: lookup, pickLang: pickLang,
              get active() { return active; } };
  root.GibeonI18n = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
