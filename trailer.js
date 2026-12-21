/* Trailer für Gibeon OS: zeichnet echte Bildschirmfotos aus bilder/ auf eine Leinwand (1920×1080).
   Die Texte stehen als <li> in .trailer-texte im HTML, damit sprachen/bauen.py sie mit übersetzt.
   render(t) ist rein zeitabhängig – so lässt sich der Trailer auch Bild für Bild als Video aufnehmen. */
(function () {
  "use strict";
  var box = document.getElementById("trailer-player");
  if (!box) return;
  var cv = box.querySelector("canvas"), g = cv.getContext("2d");
  var W = 1920, H = 1080;
  var T = [].map.call(document.querySelectorAll(".trailer-texte li"), function (li) { return li.textContent.trim(); });
  var basis = new URL(".", document.querySelector(".brandlogo").src).href; // …/bilder/

  var INK = "#1b1f3a", MUTED = "rgba(27,31,58,.66)", ACCENT = "#4f5be3";
  var FONT = 'Arial,"Liberation Sans",Helvetica,sans-serif';

  // G-Logo (wie in der Seite) als Bild
  var LOGO_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><defs>' +
    '<linearGradient id="a" x1="70" y1="120" x2="440" y2="400" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#2335c9"/><stop offset=".45" stop-color="#5a3fe0"/><stop offset=".8" stop-color="#9b5cf0"/><stop offset="1" stop-color="#c79bf7"/></linearGradient>' +
    '<linearGradient id="b" x1="120" y1="150" x2="400" y2="380" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#7f9bff"/><stop offset=".55" stop-color="#b590ff"/><stop offset="1" stop-color="#f0dcff"/></linearGradient>' +
    '<linearGradient id="c" x1="300" y1="0" x2="440" y2="0" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#7a4ce8"/><stop offset="1" stop-color="#d7b3fa"/></linearGradient></defs>' +
    '<path d="M 384.7 148.0 A 168 168 0 1 0 424.0 256.0" fill="none" stroke="url(#a)" stroke-width="84"/>' +
    '<path d="M 370.9 172.5 A 142.0 142.0 0 1 0 398.0 256.0" fill="none" stroke="url(#b)" stroke-width="30" opacity=".85"/>' +
    '<path d="M 402.7 114.3 A 204.0 204.0 0 1 0 459.9 248.9" fill="none" stroke="#1a1f8f" stroke-width="10" opacity=".35"/>' +
    '<rect x="272" y="218" width="194" height="76" rx="6" fill="url(#c)"/><rect x="272" y="218" width="194" height="18" rx="6" fill="#fff" opacity=".28"/></svg>';

  // Szenen: art "voll" = Bildschirmfoto füllt das Bild, "fenster" = schwebendes Fenster mit Text links
  var SZENEN = [
    { art: "intro", dauer: 4.2 },
    { art: "spruch", dauer: 3.6, t: [27, 28] },
    { art: "voll", bild: "aurora-anmeldung.jpg", dauer: 4.0, t: [0, 1, 2] },
    { art: "voll", bild: "aurora-widgets.jpg", dauer: 4.0, t: [3, 4, 5], fokus: [0.62, 0.3] },
    { art: "fenster", bild: "hell-gamelauncher.jpg", dauer: 3.8, t: [6, 7, 8] },
    { art: "fenster", bild: "hell-studio.jpg", dauer: 3.8, t: [9, 10, 11] },
    { art: "fenster", bild: "hell-writer.jpg", dauer: 3.8, t: [12, 13, 14] },
    { art: "fenster", bild: "hell-ki.jpg", dauer: 3.8, t: [15, 16, 17] },
    { art: "fenster", bild: "hell-software.jpg", dauer: 3.8, t: [18, 19, 20] },
    { art: "voll", bild: "aurora-kinder.jpg", dauer: 4.0, t: [21, 22, 23], fokus: [0.3, 0.35] },
    { art: "fenster", bild: "hell-einstellungen-updates.jpg", dauer: 3.8, t: [24, 25, 26] },
    { art: "outro", dauer: 5.5, t: [29, 30] }
  ];
  var BLENDE = 0.55, t0 = 0;
  SZENEN.forEach(function (s) { s.start = t0; t0 += s.dauer - BLENDE; });
  var DAUER = t0 + BLENDE;

  // ---------- Bilder laden ----------
  var bilder = {}, geladen = false, ladeVersprechen = null;
  function lade() {
    if (ladeVersprechen) return ladeVersprechen;
    var namen = ["wall-aurora.jpg"];
    SZENEN.forEach(function (s) { if (s.bild) namen.push(s.bild); });
    var liste = namen.map(function (n) {
      return new Promise(function (ok) {
        var im = new Image(); im.onload = im.onerror = function () { ok(); };
        im.src = basis + n; bilder[n] = im;
      });
    });
    liste.push(new Promise(function (ok) {
      var im = new Image(); im.onload = im.onerror = function () { ok(); };
      im.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(LOGO_SVG); bilder.G = im;
    }));
    ladeVersprechen = Promise.all(liste).then(function () { geladen = true; });
    return ladeVersprechen;
  }
  function ok(im) { return im && im.complete && im.naturalWidth > 0; }

  // ---------- Helfer ----------
  function clamp(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function easeOut(x) { x = clamp(x); return 1 - Math.pow(1 - x, 3); }
  function easeInOut(x) { x = clamp(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; }
  function rrect(x, y, w, h, r) {
    g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath();
  }
  function zeilen(text, breite) {
    var worte = text.split(" "), out = [], z = "";
    worte.forEach(function (w) {
      var probe = z ? z + " " + w : w;
      if (g.measureText(probe).width > breite && z) { out.push(z); z = w; } else z = probe;
    });
    if (z) out.push(z);
    return out;
  }
  function deckend(im, sc, fx, fy) { // Bild füllend, mit Zoom sc um den Fokuspunkt
    var r = Math.max(W / im.naturalWidth, H / im.naturalHeight) * sc;
    var w = im.naturalWidth * r, h = im.naturalHeight * r;
    g.drawImage(im, (W - w) * fx, (H - h) * fy, w, h);
  }

  // ---------- Hintergrund: Aurora-Wellen, langsam bewegt ----------
  function hintergrund(t) {
    g.fillStyle = "#eef0f8"; g.fillRect(0, 0, W, H);
    var im = bilder["wall-aurora.jpg"];
    if (ok(im)) {
      var sc = 1.12 + 0.03 * Math.sin(t * 0.35);
      var fx = 0.5 + 0.18 * Math.sin(t * 0.21), fy = 0.5 + 0.2 * Math.cos(t * 0.17);
      deckend(im, sc, fx, fy);
    }
  }

  // ---------- Text-Block (Kicker, Titel, Untertitel) ----------
  function textblock(s, lt, x, y, breite, mitte) {
    var k = T[s.t[0]] || "", ti = T[s.t[1]] || "", su = T[s.t[2]] || "";
    g.textAlign = mitte ? "center" : "left"; g.textBaseline = "alphabetic";
    var a1 = easeOut((lt - 0.25) / 0.6), a2 = easeOut((lt - 0.4) / 0.7), a3 = easeOut((lt - 0.65) / 0.7);
    g.save(); g.globalAlpha *= a1;
    g.font = "700 26px " + FONT; g.fillStyle = ACCENT;
    if ("letterSpacing" in g) g.letterSpacing = "4px";
    g.fillText(k.toUpperCase(), x, y - 22 * (1 - a1));
    if ("letterSpacing" in g) g.letterSpacing = "0px";
    g.restore();
    g.save(); g.globalAlpha *= a2; g.font = "700 70px " + FONT; g.fillStyle = INK;
    var zl = zeilen(ti, breite), yy = y + 82;
    zl.forEach(function (z) { g.fillText(z, x, yy + 26 * (1 - a2)); yy += 80; });
    g.restore();
    g.save(); g.globalAlpha *= a3; g.font = "400 32px " + FONT; g.fillStyle = MUTED;
    yy += 4;
    zeilen(su, breite).forEach(function (z) { g.fillText(z, x, yy + 20 * (1 - a3)); yy += 44; });
    g.restore();
  }

  // ---------- Szenen ----------
  function logo(cx, cy, r, a) {
    g.save(); g.globalAlpha *= a;
    g.shadowColor = "rgba(60,60,160,.28)"; g.shadowBlur = r * 0.5; g.shadowOffsetY = r * 0.12;
    g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.fillStyle = "#fff"; g.fill();
    g.shadowColor = "transparent";
    if (ok(bilder.G)) g.drawImage(bilder.G, cx - r * 0.72, cy - r * 0.72, r * 1.44, r * 1.44);
    g.restore();
  }
  function schriftzug(cx, cy, hoehe, a) { // wie im Logo: fett, dunkel
    g.save(); g.globalAlpha *= a; g.textAlign = "center"; g.textBaseline = "middle";
    g.font = "700 " + Math.round(hoehe) + "px " + FONT; g.fillStyle = INK;
    g.fillText("Gibeon OS", cx, cy); g.restore();
  }

  function intro(s, lt) {
    var p = easeOut(lt / 1.2), sp = 1 + 0.08 * Math.sin(Math.min(lt / 1.2, 1) * Math.PI);
    logo(W / 2, 440, 150 * (0.6 + 0.4 * p) * sp, p);
    schriftzug(W / 2, 680, 96, easeOut((lt - 1.0) / 0.9));
  }
  function spruch(s, lt) {
    g.textAlign = "center"; g.font = "700 96px " + FONT;
    var a1 = easeOut(lt / 0.7), a2 = easeOut((lt - 0.7) / 0.7);
    g.save(); g.globalAlpha *= a1; g.fillStyle = INK; g.fillText(T[s.t[0]], W / 2, 500 + 30 * (1 - a1)); g.restore();
    g.save(); g.globalAlpha *= a2;
    var gr = g.createLinearGradient(W / 2 - 500, 0, W / 2 + 500, 0);
    gr.addColorStop(0, "#5b67f0"); gr.addColorStop(1, "#8b5cf6"); g.fillStyle = gr;
    g.fillText(T[s.t[1]], W / 2, 630 + 30 * (1 - a2)); g.restore();
  }
  function voll(s, lt) {
    var im = bilder[s.bild]; if (!ok(im)) return;
    var p = lt / s.dauer, f = s.fokus || [0.5, 0.5];
    deckend(im, 1.0 + 0.1 * easeInOut(p), f[0], f[1]);
    // Glasfläche unten links für den Text
    var a = easeOut((lt - 0.15) / 0.6);
    g.font = "700 70px " + FONT; var nt = zeilen(T[s.t[1]] || "", 820).length;
    g.font = "400 32px " + FONT; var ns = zeilen(T[s.t[2]] || "", 820).length;
    var hoch = 86 + 82 + nt * 80 + 4 + (ns - 1) * 44 + 44, oben = H - 70 - hoch + 30 * (1 - a);
    g.save(); g.globalAlpha *= a;
    g.shadowColor = "rgba(40,50,120,.22)"; g.shadowBlur = 50; g.shadowOffsetY = 18;
    rrect(90, oben, 940, hoch, 30); g.fillStyle = "rgba(255,255,255,.9)"; g.fill();
    g.restore();
    textblock(s, lt, 150, oben + 86, 820, false);
  }
  function fenster(s, lt) {
    var im = bilder[s.bild]; if (!ok(im)) return;
    textblock(s, lt, 140, 400, 640, false);
    var p = lt / s.dauer, ein = easeOut(lt / 0.9);
    var maxW = 1020, maxH = 800, iw = im.naturalWidth, ih = im.naturalHeight;
    var r = Math.min(maxW / iw, maxH / ih), sc = (0.94 + 0.06 * ein) * (1 + 0.035 * p);
    var w = iw * r * sc, h = ih * r * sc, cx = 1350 + 60 * (1 - ein), cy = 545;
    g.save(); g.globalAlpha *= ein;
    g.shadowColor = "rgba(40,50,120,.28)"; g.shadowBlur = 70; g.shadowOffsetY = 28;
    rrect(cx - w / 2, cy - h / 2, w, h, 18); g.fillStyle = "#fff"; g.fill();
    g.shadowColor = "transparent"; g.clip();
    g.drawImage(im, cx - w / 2, cy - h / 2, w, h);
    g.restore();
    g.save(); g.globalAlpha *= ein * 0.9; rrect(cx - w / 2, cy - h / 2, w, h, 18);
    g.strokeStyle = "rgba(27,31,58,.12)"; g.lineWidth = 2; g.stroke(); g.restore();
  }
  function outro(s, lt) {
    var a = easeOut(lt / 0.9);
    logo(W / 2, 360, 110 * (0.85 + 0.15 * a), a);
    schriftzug(W / 2, 550, 76, easeOut((lt - 0.3) / 0.8));
    var a2 = easeOut((lt - 0.8) / 0.7);
    g.save(); g.globalAlpha *= a2; g.textAlign = "center"; g.font = "400 36px " + FONT; g.fillStyle = MUTED;
    g.fillText(T[s.t[0]], W / 2, 680); g.restore();
    var a3 = easeOut((lt - 1.3) / 0.7);
    g.save(); g.globalAlpha *= a3; g.font = "700 38px " + FONT;
    var tw = g.measureText(T[s.t[1]]).width + 120, bx = W / 2 - tw / 2, by = 750 + 20 * (1 - a3);
    var gr = g.createLinearGradient(bx, 0, bx + tw, 0); gr.addColorStop(0, "#5b67f0"); gr.addColorStop(1, "#8b5cf6");
    g.shadowColor = "rgba(79,91,227,.35)"; g.shadowBlur = 40; g.shadowOffsetY = 14;
    rrect(bx, by, tw, 92, 46); g.fillStyle = gr; g.fill();
    g.shadowColor = "transparent"; g.fillStyle = "#fff"; g.textAlign = "center"; g.fillText(T[s.t[1]], W / 2, by + 59);
    g.restore();
  }
  var ZEICHNE = { intro: intro, spruch: spruch, voll: voll, fenster: fenster, outro: outro };

  function render(t) {
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
    hintergrund(t);
    SZENEN.forEach(function (s) {
      var lt = t - s.start; if (lt < 0 || lt > s.dauer) return;
      var a = Math.min(clamp(lt / BLENDE), s === SZENEN[SZENEN.length - 1] ? 1 : clamp((s.dauer - lt) / BLENDE));
      if (s === SZENEN[0]) a = Math.min(1, clamp((s.dauer - lt) / BLENDE));
      if (a <= 0) return;
      g.save(); g.globalAlpha = a; ZEICHNE[s.art](s, lt); g.restore();
    });
  }

  // ---------- Bedienung ----------
  var knopf = box.querySelector(".tr-play"), pp = box.querySelector(".tr-pp"), voll_ = box.querySelector(".tr-full");
  var balken = box.querySelector(".tr-bar"), fuell = box.querySelector(".tr-fill"), zeit = box.querySelector(".tr-zeit");
  var laeuft = false, pos = 0, letzte = 0;
  function mmss(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2); }
  function zeige() {
    render(pos);
    fuell.style.width = (pos / DAUER * 100).toFixed(2) + "%";
    zeit.textContent = mmss(pos) + " / " + mmss(DAUER);
  }
  function schritt(jetzt) {
    if (!laeuft) return;
    pos += Math.min(0.1, (jetzt - letzte) / 1000); letzte = jetzt;
    if (pos >= DAUER) { pos = DAUER; laeuft = false; box.classList.remove("laeuft"); box.classList.add("fertig"); }
    zeige();
    if (laeuft) requestAnimationFrame(schritt);
  }
  function start() {
    lade().then(function () {
      if (pos >= DAUER) pos = 0;
      laeuft = true; box.classList.add("laeuft", "gestartet"); box.classList.remove("fertig");
      letzte = performance.now(); requestAnimationFrame(schritt);
    });
  }
  function halt() { laeuft = false; box.classList.remove("laeuft"); }
  knopf.addEventListener("click", start);
  pp.addEventListener("click", function () { laeuft ? halt() : start(); });
  cv.addEventListener("click", function () { if (box.classList.contains("gestartet")) (laeuft ? halt : start)(); });
  balken.addEventListener("click", function (e) {
    var r = balken.getBoundingClientRect(); pos = clamp((e.clientX - r.left) / r.width) * DAUER;
    box.classList.remove("fertig"); lade().then(zeige);
  });
  voll_.addEventListener("click", function () {
    if (document.fullscreenElement) document.exitFullscreen();
    else if (box.requestFullscreen) box.requestFullscreen();
  });
  document.addEventListener("visibilitychange", function () { if (document.hidden) halt(); });

  // Standbild erst laden, wenn der Trailer in die Nähe kommt (Seite bleibt schnell)
  var standbild = 2.4;
  function vorschau() { lade().then(function () { if (!box.classList.contains("gestartet")) { pos = 0; render(standbild); zeit.textContent = "0:00 / " + mmss(DAUER); } }); }
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (e) { if (e[0].isIntersecting) { io.disconnect(); vorschau(); } }, { rootMargin: "400px" });
    io.observe(box);
  } else vorschau();
  zeit.textContent = "0:00 / " + mmss(DAUER);

  window.gibeonTrailer = { render: render, dauer: DAUER, lade: lade };
})();
