/* Neuerungen von Gibeon OS (und Server) anzeigen – Daten veröffentlicht der Workflow
   „Neuerungen auf die Webseite“ nach daten/, sobald ein Update wirklich draußen ist. */
(function () {
  "use strict";
  var LANG = (document.documentElement.lang || "de").slice(0, 2);
  var T = {
    de: { neu: "Neu", verbessert: "Verbessert", behoben: "Behoben", hinweis: "", fehler: "Die Neuerungen konnten gerade nicht geladen werden.", leer: "Noch keine Neuerungen.", weitere: "… und {n} weitere" },
    en: { neu: "New", verbessert: "Improved", behoben: "Fixed", hinweis: "", fehler: "The release notes could not be loaded right now.", leer: "No release notes yet.", weitere: "… and {n} more" },
    fr: { neu: "Nouveau", verbessert: "Amélioré", behoben: "Corrigé", hinweis: "Les notes de version sont publiées en anglais.", fehler: "Impossible de charger les nouveautés pour le moment.", leer: "Pas encore de nouveautés.", weitere: "… et {n} de plus" },
    es: { neu: "Nuevo", verbessert: "Mejorado", behoben: "Corregido", hinweis: "Las novedades se publican en inglés.", fehler: "No se han podido cargar las novedades.", leer: "Todavía no hay novedades.", weitere: "… y {n} más" },
    it: { neu: "Novità", verbessert: "Migliorato", behoben: "Corretto", hinweis: "Le note di rilascio sono pubblicate in inglese.", fehler: "Impossibile caricare le novità al momento.", leer: "Ancora nessuna novità.", weitere: "… e altre {n}" }
  }[LANG] || null;
  if (!T) T = { neu: "Neu", verbessert: "Verbessert", behoben: "Behoben", hinweis: "", fehler: "Fehler beim Laden.", leer: "–", weitere: "… und {n} weitere" };
  var MONATE = { de: "de-DE", en: "en-GB", fr: "fr-FR", es: "es-ES", it: "it-IT" };
  var BASIS = /\/(en|fr|es|it)\//.test(location.pathname) ? "../" : "";

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function datum(iso) {
    var d = new Date(iso + "T12:00:00");
    if (isNaN(d)) return iso;
    try { return d.toLocaleDateString(MONATE[LANG] || "de-DE", { day: "numeric", month: "long", year: "numeric" }); }
    catch (e) { return iso; }
  }

  // Kurzfassung (Startseite): höchstens `punkte` Zeilen je Update, Rest als „… und N weitere“
  function eintrag(e, punkte) {
    var art = el("article", "nw-item");
    var kopf = el("div", "nw-kopf");
    kopf.appendChild(el("time", "nw-datum", datum(e.datum))).setAttribute("datetime", e.datum);
    kopf.appendChild(el("h3", "nw-titel", e.titel || ""));
    art.appendChild(kopf);
    var alle = [];
    ["neu", "verbessert", "behoben"].forEach(function (k) {
      (e[k] || []).forEach(function (t) { alle.push([k, t]); });
    });
    var ul = el("ul", "nw-liste");
    alle.slice(0, punkte || alle.length).forEach(function (p) {
      var li = el("li");
      li.appendChild(el("span", "nw-art nw-" + p[0], T[p[0]]));
      li.appendChild(document.createTextNode(" " + p[1]));
      ul.appendChild(li);
    });
    art.appendChild(ul);
    if (punkte && alle.length > punkte) {
      var mehr = el("a", "nw-weitere", T.weitere.replace("{n}", alle.length - punkte));
      mehr.href = "neuerungen.html";
      art.appendChild(mehr);
    }
    return art;
  }

  function zeigen(ziel, datei, anzahl, punkte) {
    fetch(BASIS + "daten/" + (LANG === "de" ? datei : datei.replace(".json", ".en.json")), { cache: "no-cache" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (daten) {
        ziel.textContent = "";
        var liste = (Array.isArray(daten) ? daten : []).slice(0, anzahl || 9999);
        if (!liste.length) { ziel.appendChild(el("p", "nw-leer", T.leer)); return; }
        if (T.hinweis) ziel.appendChild(el("p", "nw-hinweis", T.hinweis));
        liste.forEach(function (e) { ziel.appendChild(eintrag(e, punkte)); });
      })
      .catch(function () { ziel.textContent = ""; ziel.appendChild(el("p", "nw-leer", T.fehler)); });
  }

  document.querySelectorAll("[data-neuerungen]").forEach(function (ziel) {
    zeigen(ziel, ziel.getAttribute("data-neuerungen"), parseInt(ziel.getAttribute("data-anzahl"), 10) || 0,
           parseInt(ziel.getAttribute("data-punkte"), 10) || 0);
  });
})();
