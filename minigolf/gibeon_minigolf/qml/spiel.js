.pragma library
// Minigolf für Gibeon OS – Physik und Regeln ohne Qt (mit Node prüfbar).
//
// Spielfeld 880 × 600. Eine Bahn: { name, par, rand: [[x,y]…] (Bande als Vieleck), abschlag: [x,y],
//   loch: [x,y], teile: [ … Hindernisse … ] }. Kurs: { id, name, reibung, bahnen: [9 Bahnen] }.
// Hindernisse (t =):
//   "wand"   { punkte }               feste Mauer (Vieleck)
//   "pilz"   { x, y, r }              runder Prellpilz, gibt etwas Schwung dazu
//   "muehle" { x, y, l, w, tempo }    sich drehender Balken (tempo in Umdrehungen/s, negativ = links)
//   "sand"   { x, y, rx, ry }         bremst stark          "schnee" { … } bremst stark (Eiswelt)
//   "wasser" { x, y, rx, ry }         Ball geht unter: 1 Strafschlag, zurück an die Stelle vor dem Schlag
//   "welle"  { x, y, w, h, fx, fy }   Schiebt den Ball im Takt der Wellen (Strand)
//   "planet" { x, y, r, g }           fester Planet, zieht den Ball mit Schwerkraft an (Weltraum)
//   "sog"    { x, y, r, g }           Schwarzes Loch: zieht an und verschluckt (wie Wasser)
//   "portal" { x1, y1, x2, y2 }       hinein bei 1, heraus bei 2 – mit gleichem Schwung

var W = 880, H = 600;
var BALL = 8;                    // Radius
var LOCH = 12;                   // Radius des Lochs
var VMAX = 1050;                 // Schlag mit voller Kraft (Einheiten/s)
var BREMSE = 230;                // Rollreibung auf normalem Rasen (Einheiten/s²)
var BANDE = 0.78;
var EINLOCH_TEMPO = 340;         // schneller rollt der Ball über das Loch hinweg
var MAX_SCHLAEGE = 10;

// Geräusche: die Physik merkt sich nur, was passiert ist; die Oberfläche spielt es ab und leert die Liste
function klang(st, art, staerke) {
    if (!st.klaenge) st.klaenge = [];
    if (st.klaenge.length < 24) st.klaenge.push({ art: art, staerke: Math.max(0, Math.min(1, staerke)) });
}

function abstand(ax, ay, bx, by) { return Math.sqrt((ax - bx) * (ax - bx) + (ay - by) * (ay - by)); }

function inEllipse(o, x, y) {
    var dx = (x - o.x) / o.rx, dy = (y - o.y) / o.ry;
    return dx * dx + dy * dy <= 1;
}

function inVieleck(p, x, y) {
    var drin = false;
    for (var i = 0, j = p.length - 1; i < p.length; j = i++) {
        var xi = p[i][0], yi = p[i][1], xj = p[j][0], yj = p[j][1];
        if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) drin = !drin;
    }
    return drin;
}

// ---- Spielstand ---------------------------------------------------------------------------------

function neueRunde(kurs, namen, farben, reihenfolge) {
    var spieler = [];
    for (var i = 0; i < namen.length; i++)
        spieler.push({ name: namen[i], farbe: farben[i], punkte: [], x: 0, y: 0, vx: 0, vy: 0,
                       aufBahn: false, fertig: false, schlaege: 0, vorher: null, sinkt: 0 });
    var st = { kurs: kurs, bahn: 0, spieler: spieler, dran: 0, reihenfolge: reihenfolge || "schlag",
               phase: "zielen", zeit: 0, meldung: null, ende: false };
    bahnStarten(st, 0);
    return st;
}

function aktuelleBahn(st) { return st.kurs.bahnen[st.bahn]; }

function bahnStarten(st, nr) {
    st.bahn = nr;
    var b = aktuelleBahn(st);
    st.spieler.forEach(function (s) {
        s.x = b.abschlag[0]; s.y = b.abschlag[1]; s.vx = 0; s.vy = 0;
        s.aufBahn = false; s.fertig = false; s.schlaege = 0; s.vorher = null; s.sinkt = 0;
    });
    st.dran = 0;
    st.phase = "zielen";
    st.meldung = null;
}

function schlagen(st, winkel, kraft) {
    var s = st.spieler[st.dran];
    if (st.phase !== "zielen" || s.fertig) return;
    kraft = Math.max(0.03, Math.min(1, kraft));
    if (!s.aufBahn) {           // Abschlag: Ball kommt erst jetzt auf die Bahn
        var b = aktuelleBahn(st);
        s.x = b.abschlag[0]; s.y = b.abschlag[1]; s.aufBahn = true;
    }
    s.vorher = [s.x, s.y];
    var v = VMAX * Math.pow(kraft, 1.2);
    s.vx = Math.cos(winkel) * v; s.vy = Math.sin(winkel) * v;
    s.schlaege++;
    klang(st, "schlag", 0.25 + 0.75 * kraft);
    st.phase = "rollt";
    st.rollzeit = 0;
    st.meldung = null;
}

function rollt(st) {
    return st.spieler.some(function (s) { return s.aufBahn && !s.fertig && (s.vx !== 0 || s.vy !== 0 || s.sinkt > 0); });
}

// Kollision Kreis–Strecke: schiebt den Ball heraus und lässt ihn abprallen
function strecke(s, ax, ay, bx, by, radius, faktor, wandVx, wandVy) {
    var dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy;
    var t = l2 ? ((s.x - ax) * dx + (s.y - ay) * dy) / l2 : 0;
    t = Math.max(0, Math.min(1, t));
    var px = ax + dx * t, py = ay + dy * t;
    var nx = s.x - px, ny = s.y - py, d = Math.sqrt(nx * nx + ny * ny);
    var min = BALL + (radius || 0);
    if (d >= min || d === 0) return false;
    nx /= d; ny /= d;
    s.x = px + nx * min; s.y = py + ny * min;
    var rvx = s.vx - (wandVx || 0), rvy = s.vy - (wandVy || 0);
    var vn = rvx * nx + rvy * ny;
    if (vn < 0) {
        s.prall = Math.max(s.prall || 0, -vn);
        rvx -= (1 + (faktor || BANDE)) * vn * nx; rvy -= (1 + (faktor || BANDE)) * vn * ny;
        s.vx = rvx + (wandVx || 0); s.vy = rvy + (wandVy || 0);
    }
    return true;
}

function vieleckKanten(s, p, faktor) {
    for (var i = 0, j = p.length - 1; i < p.length; j = i++)
        strecke(s, p[j][0], p[j][1], p[i][0], p[i][1], 0, faktor);
}

function muehlenEnden(o, zeit) {
    var a = (o.start || 0) + zeit * (o.tempo || 0.25) * Math.PI * 2;
    var c = Math.cos(a) * o.l / 2, d = Math.sin(a) * o.l / 2;
    return [o.x - c, o.y - d, o.x + c, o.y + d, a];
}

function schritt(st, dt) {
    st.zeit += dt;
    var b = aktuelleBahn(st), k = st.kurs;
    for (var i = 0; i < st.spieler.length; i++) {
        var s = st.spieler[i];
        if (!s.aufBahn || s.fertig) continue;
        if (s.sinkt > 0) {                         // versinkt im Loch / Wasser
            s.sinkt -= dt;
            if (s.sinkt <= 0) { s.sinkt = 0; if (s.untergang) zurueckLegen(st, s); else einlochen(st, s); }
            continue;
        }
        if (s.vx === 0 && s.vy === 0) {
            // auch ein liegender Ball wird von einer Windmühle angeschoben
            muehlen(st, s, b);
            continue;
        }
        var reibung = BREMSE * (k.reibung || 1);
        var fx = 0, fy = 0;
        b.teile.forEach(function (o) {
            if ((o.t === "sand" || o.t === "schnee") && inEllipse(o, s.x, s.y)) reibung = BREMSE * 4.2;
            else if (o.t === "welle" && s.x > o.x && s.x < o.x + o.w && s.y > o.y && s.y < o.y + o.h) {
                var takt = Math.sin(st.zeit * Math.PI * 2 / (o.takt || 2.4));
                fx += o.fx * takt; fy += o.fy * takt;
            } else if (o.t === "planet" || o.t === "sog") {
                var d = abstand(s.x, s.y, o.x, o.y);
                if (d < o.r * 4.5 && d > 1) {
                    var g = o.g / Math.max(d * d, o.r * o.r) * 1000;
                    fx += (o.x - s.x) / d * g; fy += (o.y - s.y) / d * g;
                }
            }
        });
        s.vx += fx * dt; s.vy += fy * dt;
        var v = Math.sqrt(s.vx * s.vx + s.vy * s.vy);
        var nv = v - reibung * dt;
        var schwerkraft = fx !== 0 || fy !== 0;
        if (nv < (schwerkraft ? 2 : 6)) {
            // in einem Schwerefeld oder auf einer Welle bleibt der Ball erst liegen, wenn die Kraft klein ist
            if (!schwerkraft || Math.sqrt(fx * fx + fy * fy) < reibung * 0.9) { s.vx = 0; s.vy = 0; }
            else { s.vx *= 0.5; s.vy *= 0.5; }
        } else { s.vx *= nv / v; s.vy *= nv / v; }
        s.x += s.vx * dt; s.y += s.vy * dt;

        // Bande und Hindernisse
        s.prall = 0; s.pilzPrall = 0;
        vieleckKanten(s, b.rand);
        for (var n = 0; n < b.teile.length; n++) {
            var o = b.teile[n];
            if (o.t === "wand") vieleckKanten(s, o.punkte);
            else if (o.t === "pilz") pilz(s, o.x, o.y, o.r, 1.12);
            else if (o.t === "planet") pilz(s, o.x, o.y, o.r, 0.7);
            else if (o.t === "wasser" && inEllipse(o, s.x, s.y)) { untergehen(st, s, "Ins Wasser – 1 Strafschlag"); break; }
            else if (o.t === "sog" && abstand(s.x, s.y, o.x, o.y) < o.r) { untergehen(st, s, "Vom Schwarzen Loch verschluckt – 1 Strafschlag"); break; }
            else if (o.t === "portal" && !s.portalSperre && abstand(s.x, s.y, o.x1, o.y1) < 16) {
                s.x = o.x2; s.y = o.y2; s.portalSperre = 0.25; klang(st, "portal", 0.7);
            }
        }
        if (s.prall > 35) klang(st, "wand", s.prall / (VMAX * 0.7));
        if (s.pilzPrall > 35) klang(st, "pilz", s.pilzPrall / (VMAX * 0.7));
        if (s.portalSperre) { s.portalSperre -= dt; if (s.portalSperre <= 0) s.portalSperre = 0; }
        muehlen(st, s, b);
        // Sicherheitsnetz: Ball außerhalb der Bande (sehr schneller Ball) → zurück an die Stelle vor dem Schlag
        if (!inVieleck(b.rand, s.x, s.y) && s.sinkt === 0) zurueckLegen(st, s, true);

        // Loch
        var dl = abstand(s.x, s.y, b.loch[0], b.loch[1]);
        if (dl < LOCH && s.sinkt === 0) {
            var vv = Math.sqrt(s.vx * s.vx + s.vy * s.vy);
            if (vv < EINLOCH_TEMPO) { klang(st, "loch", 0.8); s.sinkt = 0.35; s.untergang = false; s.vx = 0; s.vy = 0; s.x = b.loch[0]; s.y = b.loch[1]; }
            else {                                  // zu schnell: Ball springt über den Rand, leicht abgelenkt
                var nx = (s.x - b.loch[0]) / (dl || 1), ny = (s.y - b.loch[1]) / (dl || 1);
                s.vx += nx * vv * 0.12; s.vy += ny * vv * 0.12;
            }
        }
    }
    // Ball an Ball (beide auf der Bahn)
    for (var a = 0; a < st.spieler.length; a++) for (var c = a + 1; c < st.spieler.length; c++) {
        var p = st.spieler[a], q = st.spieler[c];
        if (!p.aufBahn || !q.aufBahn || p.fertig || q.fertig || p.sinkt || q.sinkt) continue;
        var dx = q.x - p.x, dy = q.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
        if (d >= 2 * BALL || d === 0) continue;
        var nx2 = dx / d, ny2 = dy / d, ueber = (2 * BALL - d) / 2;
        p.x -= nx2 * ueber; p.y -= ny2 * ueber; q.x += nx2 * ueber; q.y += ny2 * ueber;
        var rel = (p.vx - q.vx) * nx2 + (p.vy - q.vy) * ny2;
        if (rel > 0) { if (rel > 25) klang(st, "ball", rel / (VMAX * 0.6)); var imp = rel * 0.95; p.vx -= imp * nx2; p.vy -= imp * ny2; q.vx += imp * nx2; q.vy += imp * ny2; }
    }
    if (st.phase === "rollt") {
        // Sicherung: kreist ein Ball endlos (Planet, Welle, Mühle), bleibt er nach 12 s liegen
        st.rollzeit = (st.rollzeit || 0) + dt;
        if (st.rollzeit > 12) st.spieler.forEach(function (s) { if (s.sinkt <= 0) { s.vx = 0; s.vy = 0; } });
        if (!rollt(st)) nachDemSchlag(st);
    }
}

function muehlen(st, s, b) {
    for (var n = 0; n < b.teile.length; n++) {
        var o = b.teile[n];
        if (o.t !== "muehle") continue;
        var e = muehlenEnden(o, st.zeit);
        // Geschwindigkeit des Balkens am Berührpunkt (ω × r)
        var om = (o.tempo || 0.25) * Math.PI * 2;
        var rx = s.x - o.x, ry = s.y - o.y;
        var lag = s.vx === 0 && s.vy === 0;
        if (strecke(s, e[0], e[1], e[2], e[3], o.w / 2, 0.6, -om * ry, om * rx) && lag) {
            if (s.vx * s.vx + s.vy * s.vy < 36) { s.vx *= 3; s.vy *= 3; }
        }
    }
}

function pilz(s, x, y, r, faktor) {
    var dx = s.x - x, dy = s.y - y, d = Math.sqrt(dx * dx + dy * dy), min = r + BALL;
    if (d >= min || d === 0) return;
    var nx = dx / d, ny = dy / d;
    s.x = x + nx * min; s.y = y + ny * min;
    var vn = s.vx * nx + s.vy * ny;
    if (vn < 0) { s.pilzPrall = Math.max(s.pilzPrall || 0, -vn); s.vx -= (1 + faktor) * vn * nx; s.vy -= (1 + faktor) * vn * ny; }
}

function untergehen(st, s, text) {
    klang(st, text.indexOf("Wasser") >= 0 ? "wasser" : "sog", 0.8);
    s.sinkt = 0.5; s.untergang = true; s.vx = 0; s.vy = 0;
    st.meldung = { t: text, a: [] };
}

function zurueckLegen(st, s, ohneStrafe) {
    if (!ohneStrafe) s.schlaege++;
    var p = s.vorher || aktuelleBahn(st).abschlag;
    s.x = p[0]; s.y = p[1]; s.vx = 0; s.vy = 0; s.sinkt = 0; s.untergang = false;
    if (s.schlaege >= MAX_SCHLAEGE) aufgeben(st, s);
}

function einlochen(st, s) {
    s.fertig = true; s.vx = 0; s.vy = 0;
    var b = aktuelleBahn(st);
    var diff = s.schlaege - b.par;
    var wort = s.schlaege === 1 ? "Ass!" : diff <= -2 ? "Eagle!" : diff === -1 ? "Birdie!" : diff === 0 ? "Par" : diff === 1 ? "Bogey" : "eingelocht";
    st.meldung = { t: "{0}: {1} – {2} Schläge", a: [s.name, wort, s.schlaege], wort: wort };
}

function aufgeben(st, s) {
    s.fertig = true; s.vx = 0; s.vy = 0; s.schlaege = MAX_SCHLAEGE; s.aufBahn = false;
    st.meldung = { t: "{0}: höchstens {1} Schläge pro Bahn", a: [s.name, MAX_SCHLAEGE] };
}

function nachDemSchlag(st) {
    st.spieler.forEach(function (s) { if (!s.fertig && s.schlaege >= MAX_SCHLAEGE) aufgeben(st, s); });
    if (st.spieler.every(function (s) { return s.fertig; })) {
        st.spieler.forEach(function (s) { s.punkte[st.bahn] = s.schlaege; });
        st.phase = "bahnEnde";
        return;
    }
    st.dran = naechster(st);
    st.phase = "zielen";
}

// Wer schlägt als Nächstes?
function naechster(st) {
    var offen = [];
    st.spieler.forEach(function (s, i) { if (!s.fertig) offen.push(i); });
    if (st.reihenfolge === "bahn") {
        // Bahn für Bahn: wer dran ist, bleibt dran, bis er eingelocht hat
        return st.spieler[st.dran].fertig ? offen[0] : st.dran;
    }
    // abwechselnd: wer noch nicht abgeschlagen hat, zuerst; sonst wer weiter vom Loch weg liegt
    var b = aktuelleBahn(st);
    var ohneAbschlag = offen.filter(function (i) { return !st.spieler[i].aufBahn; });
    if (ohneAbschlag.length) return ohneAbschlag[0];
    var best = offen[0], bd = -1;
    offen.forEach(function (i) {
        var s = st.spieler[i], d = abstand(s.x, s.y, b.loch[0], b.loch[1]);
        if (d > bd) { bd = d; best = i; }
    });
    return best;
}

function naechsteBahn(st) {
    if (st.bahn + 1 >= st.kurs.bahnen.length) { st.phase = "ende"; st.ende = true; return; }
    bahnStarten(st, st.bahn + 1);
}

function summe(s) { return s.punkte.reduce(function (a, b) { return a + (b || 0); }, 0); }
function parSumme(kurs, bis) {
    var n = 0;
    for (var i = 0; i < (bis === undefined ? kurs.bahnen.length : bis); i++) n += kurs.bahnen[i].par;
    return n;
}

// Ist der Platz für den Ball gerade frei (nicht in einer Mauer/einem Pilz)? – für Tests
function frei(b, x, y) {
    if (!inVieleck(b.rand, x, y)) return false;
    return b.teile.every(function (o) {
        if (o.t === "wand") return !inVieleck(o.punkte, x, y);
        if (o.t === "pilz" || o.t === "planet") return abstand(x, y, o.x, o.y) > o.r + BALL;
        if (o.t === "wasser") return !inEllipse(o, x, y);
        if (o.t === "sog") return abstand(x, y, o.x, o.y) > o.r * 2;
        return true;
    });
}
