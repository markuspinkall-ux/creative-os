.pragma library
// Billard für Gibeon OS – Physik, 8-Ball-Regeln, Hilfslinie und Computergegner ohne Qt,
// damit sich alles auch mit Node prüfen lässt.
//
// Tisch: Spielfläche 1000 × 500 (Einheiten ≈ 2,54 mm), Ursprung links oben, Bande innen an den Rändern.
// Kugel: { n: 0 (weiß) … 15, x, y, vx, vy, drin: false }
// Stand: { modus: "computer"|"zweit"|"training", stufe: 0–2, kugeln, dran: 0|1, gruppe: [null,null],
//          phase: "zielen"|"rollt"|"legen"|"ende", sieger, meldung, anstoss, zug }

var W = 1000, H = 500;
var R = 11.25;                 // Kugelradius
var VMAX = 2400;               // Tempo bei voller Kraft (Einheiten/s)
var ROLL = 520;                // Bremsung durch das Tuch (Einheiten/s²)
var ZAEH = 0.18;               // zusätzliche geschwindigkeitsabhängige Bremsung (1/s)
var BANDE = 0.78;              // Rückprall an der Bande
var KUGEL = 0.96;              // Rückprall Kugel an Kugel
var STILL = 4;                 // darunter steht eine Kugel
var KOPF_X = 250, FUSS_X = 750;

// Taschen: Mitte und Fangradius; Öffnungen in den Banden, durch die Kugeln hineinrollen
var TASCHEN = [
    { x: 4, y: 4, r: 24 }, { x: 500, y: -6, r: 21 }, { x: 996, y: 4, r: 24 },
    { x: 4, y: 496, r: 24 }, { x: 500, y: 506, r: 21 }, { x: 996, y: 496, r: 24 }
];
var ECKE = 30, SEITE = 22;     // halbe Breite der Öffnungen entlang der Bande

// Geräusche: die Physik merkt sich nur, was passiert ist; die Oberfläche spielt es ab und leert die Liste
function klang(st, art, staerke) {
    if (!st.klaenge) st.klaenge = [];
    if (st.klaenge.length < 24) st.klaenge.push({ art: art, staerke: Math.max(0, Math.min(1, staerke)) });
}

function gruppeVon(n) { return n === 0 ? "weiss" : n === 8 ? "acht" : n < 8 ? "volle" : "halbe"; }

function rng(seed) {
    var s = (seed >>> 0) || 1;
    return function () { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
}

function aufbau(rand) {
    // Dreieck: Spitze auf dem Fußpunkt, die 8 in der Mitte, hinten links/rechts eine volle und eine halbe
    var rest = [1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15];
    for (var i = rest.length - 1; i > 0; i--) {
        var j = Math.floor(rand() * (i + 1)); var t = rest[i]; rest[i] = rest[j]; rest[j] = t;
    }
    var plaetze = [];
    for (var r = 0; r < 5; r++) for (var k = 0; k <= r; k++)
        plaetze.push({ x: FUSS_X + r * R * Math.sqrt(3) * 1.002, y: H / 2 + (k - r / 2) * R * 2.004 });
    var belegt = new Array(15);
    belegt[4] = 8;                                   // Mitte der dritten Reihe
    var v = rest.indexOf(rest.filter(function (n) { return n < 8; })[0]);
    var vv = rest.splice(v, 1)[0];
    var h = rest.indexOf(rest.filter(function (n) { return n > 8; })[0]);
    var hh = rest.splice(h, 1)[0];
    if (rand() < 0.5) { belegt[10] = vv; belegt[14] = hh; } else { belegt[10] = hh; belegt[14] = vv; }
    for (var p = 0; p < 15; p++) if (belegt[p] === undefined) belegt[p] = rest.shift();
    var kugeln = [{ n: 0, x: KOPF_X, y: H / 2, vx: 0, vy: 0, drin: false }];
    for (var q = 0; q < 15; q++)
        kugeln.push({ n: belegt[q], x: plaetze[q].x, y: plaetze[q].y + (rand() - 0.5) * 0.02, vx: 0, vy: 0, drin: false });
    return kugeln;
}

function neuesSpiel(modus, stufe, seed) {
    var rand = rng(seed === undefined ? Math.floor(Math.random() * 4294967295) : seed);
    return {
        modus: modus || "computer", stufe: stufe === undefined ? 1 : stufe,
        kugeln: aufbau(rand), dran: 0, gruppe: [null, null], phase: "zielen",
        sieger: -1, meldung: m(modus === "training" ? "Freies Training – stoß einfach drauflos" : "Anstoß"),
        anstoss: true, zug: 0, effet: 0, seed: Math.floor(rand() * 4294967295),
        // Merker während eines Stoßes
        ersterKontakt: -1, versenkt: [], bandeNachKontakt: false, effetFrei: false, stossRichtung: [1, 0]
    };
}

// Meldung: Vorlage (wird in der Oberfläche übersetzt) und Einsetzwerte
function m(t, a) { return { t: t, a: a || [] }; }

function kopie(st) { return JSON.parse(JSON.stringify(st)); }
function weisse(st) { return st.kugeln[0]; }
function aufTisch(st) { return st.kugeln.filter(function (k) { return !k.drin; }); }
function rollt(st) { return st.kugeln.some(function (k) { return !k.drin && (k.vx !== 0 || k.vy !== 0); }); }

// ---- Stoß --------------------------------------------------------------------------------------

function stossen(st, winkel, kraft, effet) {
    var w = weisse(st);
    kraft = Math.max(0.02, Math.min(1, kraft));
    var v = VMAX * Math.pow(kraft, 1.15);
    w.vx = Math.cos(winkel) * v; w.vy = Math.sin(winkel) * v;
    st.effet = Math.max(-1, Math.min(1, effet || 0));
    st.stossRichtung = [Math.cos(winkel), Math.sin(winkel)];
    klang(st, "stoss", 0.3 + 0.7 * kraft);
    st.ersterKontakt = -1; st.versenkt = []; st.bandeNachKontakt = false; st.effetFrei = st.effet !== 0;
    st.phase = "rollt";
    st.zug++;
}

function inOeffnungX(x) {
    return x < ECKE || x > W - ECKE || Math.abs(x - W / 2) < SEITE;
}
function inOeffnungY(y) { return y < ECKE || y > H - ECKE; }

// Ein Zeitschritt; dt in Sekunden. Wird mehrfach pro Bild aufgerufen (Unterschritte).
function schritt(st, dt) {
    var ks = st.kugeln, i, j, k;
    for (i = 0; i < ks.length; i++) {
        k = ks[i];
        if (k.drin || (k.vx === 0 && k.vy === 0)) continue;
        k.x += k.vx * dt; k.y += k.vy * dt;
        var v = Math.sqrt(k.vx * k.vx + k.vy * k.vy);
        var nv = v - (ROLL + ZAEH * v) * dt;
        if (nv < STILL) { k.vx = 0; k.vy = 0; } else { k.vx *= nv / v; k.vy *= nv / v; }
        // Banden (nicht in den Taschenöffnungen)
        if (k.y < R && !inOeffnungX(k.x)) { k.y = R; k.vy = -k.vy * BANDE; k.vx *= 0.96; bande(st, k, k.vy); }
        if (k.y > H - R && !inOeffnungX(k.x)) { k.y = H - R; k.vy = -k.vy * BANDE; k.vx *= 0.96; bande(st, k, k.vy); }
        if (k.x < R && !inOeffnungY(k.y)) { k.x = R; k.vx = -k.vx * BANDE; k.vy *= 0.96; bande(st, k, k.vx); }
        if (k.x > W - R && !inOeffnungY(k.y)) { k.x = W - R; k.vx = -k.vx * BANDE; k.vy *= 0.96; bande(st, k, k.vx); }
        // Taschen
        for (var t = 0; t < TASCHEN.length; t++) {
            var T = TASCHEN[t], dx = k.x - T.x, dy = k.y - T.y;
            if (dx * dx + dy * dy < T.r * T.r) { versenken(st, k, t); break; }
        }
        // weit hinter der Bande (durch eine Öffnung gerutscht) → nächste Tasche
        if (!k.drin && (k.x < -R || k.x > W + R || k.y < -R || k.y > H + R)) versenken(st, k, naechsteTasche(k));
    }
    // Kugel an Kugel
    for (i = 0; i < ks.length; i++) {
        var a = ks[i]; if (a.drin) continue;
        for (j = i + 1; j < ks.length; j++) {
            var b = ks[j]; if (b.drin) continue;
            var ddx = b.x - a.x, ddy = b.y - a.y, d2 = ddx * ddx + ddy * ddy;
            if (d2 >= 4 * R * R || d2 === 0) continue;
            var d = Math.sqrt(d2), nx = ddx / d, ny = ddy / d;
            // auseinanderschieben
            var ueber = (2 * R - d) / 2;
            a.x -= nx * ueber; a.y -= ny * ueber; b.x += nx * ueber; b.y += ny * ueber;
            var rel = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny;
            if (rel <= 0) continue;
            var imp = rel * (1 + KUGEL) / 2;
            a.vx -= imp * nx; a.vy -= imp * ny; b.vx += imp * nx; b.vy += imp * ny;
            if (rel > 25) klang(st, "kugel", rel / (VMAX * 0.55));
            var weissIst = a.n === 0 ? a : b.n === 0 ? b : null, andere = weissIst === a ? b : a;
            if (weissIst && st.ersterKontakt < 0) {
                st.ersterKontakt = andere.n;
                // Effet: Nachläufer (oben) läuft weiter, Rückläufer (unten) kommt zurück
                if (st.effetFrei) {
                    var s = st.effet * rel * 0.55;
                    weissIst.vx += st.stossRichtung[0] * s; weissIst.vy += st.stossRichtung[1] * s;
                    st.effetFrei = false;
                }
            }
        }
    }
    if (!rollt(st) && st.phase === "rollt") auswerten(st);
}

function bande(st, k, v) {
    if (st.ersterKontakt >= 0) st.bandeNachKontakt = true;
    if (Math.abs(v || 0) > 60) klang(st, "bande", Math.abs(v) / (VMAX * 0.6));
}

function naechsteTasche(k) {
    var best = 0, bd = 1e9;
    for (var t = 0; t < TASCHEN.length; t++) {
        var d = Math.pow(k.x - TASCHEN[t].x, 2) + Math.pow(k.y - TASCHEN[t].y, 2);
        if (d < bd) { bd = d; best = t; }
    }
    return best;
}

function versenken(st, k, tasche) {
    klang(st, "tasche", 0.4 + Math.min(0.6, Math.sqrt(k.vx * k.vx + k.vy * k.vy) / VMAX));
    k.drin = true; k.vx = 0; k.vy = 0; k.tasche = tasche;
    st.versenkt.push(k.n);
}

// Freien Platz für eine Kugel suchen (Weiße zurücklegen, 8 wieder aufsetzen)
function frei(st, x, y, ohne) {
    return st.kugeln.every(function (k) {
        return k.drin || k === ohne || Math.pow(k.x - x, 2) + Math.pow(k.y - y, 2) >= 4 * R * R * 1.02;
    });
}
function platzieren(st, k, x, y) {
    for (var d = 0; d < 400; d += 3) {
        var px = x - d, py = y;
        if (px > R && frei(st, px, py, k)) { k.x = px; k.y = py; k.drin = false; k.vx = 0; k.vy = 0; return; }
        px = x + d;
        if (px < W - R && frei(st, px, py, k)) { k.x = px; k.y = py; k.drin = false; k.vx = 0; k.vy = 0; return; }
    }
}

// Darf die Weiße (Kugel in der Hand) hier liegen?
function legenErlaubt(st, x, y) {
    if (x < R || x > W - R || y < R || y > H - R) return false;
    return frei(st, x, y, weisse(st));
}
function weisseLegen(st, x, y) {
    if (!legenErlaubt(st, x, y)) return false;
    var w = weisse(st); w.x = x; w.y = y; w.drin = false; w.vx = 0; w.vy = 0;
    st.phase = "zielen";
    return true;
}

function eigeneGruppe(st, spieler) { return st.gruppe[spieler]; }
function rest(st, gruppe) {
    return st.kugeln.filter(function (k) { return !k.drin && gruppeVon(k.n) === gruppe; }).length;
}
// Welche Kugel muss der Spieler als Nächstes treffen?
function ziel(st, spieler) {
    var g = st.gruppe[spieler];
    if (!g) return "offen";
    return rest(st, g) === 0 ? "acht" : g;
}

// ---- Regeln nach dem Stoß -----------------------------------------------------------------------

function auswerten(st) {
    var w = weisse(st);
    var p = st.dran, andererSpieler = 1 - p;
    var versenkt = st.versenkt.filter(function (n) { return n !== 0; });
    var weissDrin = w.drin;
    var anstoss = st.anstoss;
    st.anstoss = false;

    if (st.modus === "training") {
        if (weissDrin) { w.drin = false; platzieren(st, w, KOPF_X, H / 2); st.meldung = m("Weiße versenkt – sie liegt wieder auf dem Kopfpunkt"); }
        else st.meldung = versenkt.length ? m("Versenkt: {0}", [versenkt.join(", ")]) : m("");
        if (aufTisch(st).length === 1) { st.kugeln = aufbau(rng(st.seed++)); st.meldung = m("Alle versenkt – neu aufgebaut"); }
        st.phase = "zielen";
        return;
    }

    var zielVorher = ziel(st, p);
    var erster = st.ersterKontakt;
    var foul = "";
    if (weissDrin) foul = "Weiße versenkt";
    else if (erster < 0) foul = "Keine Kugel getroffen";
    else if (zielVorher === "acht" && erster !== 8) foul = "Zuerst muss die 8 getroffen werden";
    else if (zielVorher !== "offen" && zielVorher !== "acht" && gruppeVon(erster) !== zielVorher) foul = "Falsche Kugel zuerst getroffen";
    else if (zielVorher === "offen" && erster === 8 && !anstoss) foul = "Die 8 darf nicht zuerst getroffen werden";
    else if (!anstoss && versenkt.length === 0 && !st.bandeNachKontakt) foul = "Nach dem Treffer keine Bande berührt";

    // die 8
    if (versenkt.indexOf(8) >= 0) {
        if (anstoss) {
            var acht = st.kugeln.filter(function (k) { return k.n === 8; })[0];
            platzieren(st, acht, FUSS_X, H / 2);
            versenkt = versenkt.filter(function (n) { return n !== 8; });
            st.meldung = m("Die 8 beim Anstoß – sie kommt zurück auf den Fußpunkt");
        } else {
            st.phase = "ende";
            st.sieger = zielVorher === "acht" && !foul ? p : andererSpieler;
            st.meldung = st.sieger === p ? m("Die 8 sauber versenkt") : m(zielVorher === "acht" ? "Die 8 versenkt, aber mit Foul" : "Die 8 zu früh versenkt");
            if (weissDrin) { w.drin = false; platzieren(st, w, KOPF_X, H / 2); }
            return;
        }
    }

    // Gruppen festlegen: erste richtig versenkte Kugel nach dem Anstoß
    if (!foul && !anstoss && zielVorher === "offen" && versenkt.length) {
        var g = gruppeVon(versenkt[0]);
        st.gruppe[p] = g; st.gruppe[andererSpieler] = g === "volle" ? "halbe" : "volle";
    }

    var eigeneDrin = versenkt.filter(function (n) {
        var z = st.gruppe[p];
        return !z || zielVorher === "offen" ? n !== 8 : gruppeVon(n) === z;
    }).length;

    if (foul) {
        st.dran = andererSpieler;
        st.phase = "legen";                 // die Weiße bleibt „drin“, bis sie neu gelegt wird
        st.meldung = m("Foul: {0} · Kugel in der Hand: {1}", [foul, name(st, st.dran)]);
    } else if (eigeneDrin > 0) {
        st.phase = "zielen";
        st.meldung = m("Versenkt: {0} · Nächster Stoß: {1}", [versenkt.join(", "), name(st, p)]);
    } else {
        st.dran = andererSpieler;
        st.phase = "zielen";
        st.meldung = m(anstoss ? "Anstoß ohne Versenken · Nächster Stoß: {0}" : "Nichts versenkt · Nächster Stoß: {0}", [name(st, st.dran)]);
    }
}

function name(st, spieler) {
    if (st.modus === "computer") return spieler === 0 ? "Du" : "Computer";
    return spieler === 0 ? "Spieler 1" : "Spieler 2";
}

function computerDran(st) { return st.modus === "computer" && st.dran === 1 && st.phase !== "ende"; }

// ---- Hilfslinie ----------------------------------------------------------------------------------
// Wohin läuft die Weiße? Ergebnis: Weg der Weißen bis zum Treffpunkt, Geisterkugel (wo sie die
// Zielkugel berührt), Laufrichtung der getroffenen Kugel und Ablenkung der Weißen (90°-Regel).

function strahlKugel(px, py, dx, dy, k) {
    var fx = px - k.x, fy = py - k.y;
    var b = fx * dx + fy * dy, c = fx * fx + fy * fy - 4 * R * R;
    var disk = b * b - c;
    if (disk < 0) return -1;
    var t = -b - Math.sqrt(disk);
    return t > 0.001 ? t : -1;
}

function strahlBande(px, py, dx, dy) {
    var t = 1e9, nx = 0, ny = 0, tt;
    if (dx > 0) { tt = (W - R - px) / dx; if (tt < t) { t = tt; nx = -1; ny = 0; } }
    if (dx < 0) { tt = (R - px) / dx; if (tt < t) { t = tt; nx = 1; ny = 0; } }
    if (dy > 0) { tt = (H - R - py) / dy; if (tt < t) { t = tt; nx = 0; ny = -1; } }
    if (dy < 0) { tt = (R - py) / dy; if (tt < t) { t = tt; nx = 0; ny = 1; } }
    return { t: Math.max(0, t), nx: nx, ny: ny };
}

function hilfslinie(st, winkel, kraft) {
    var w = weisse(st);
    var dx = Math.cos(winkel), dy = Math.sin(winkel);
    var px = w.x, py = w.y, weg = [[px, py]];
    var ergebnis = { weg: weg, geist: null, kugel: -1, kugelRichtung: null, weissRichtung: null, erlaubt: true };
    for (var sprung = 0; sprung < 2; sprung++) {
        var best = -1, bt = 1e9;
        st.kugeln.forEach(function (k, idx) {
            if (k.drin || k.n === 0) return;
            var t = strahlKugel(px, py, dx, dy, k);
            if (t > 0 && t < bt) { bt = t; best = idx; }
        });
        var bd = strahlBande(px, py, dx, dy);
        if (best >= 0 && bt < bd.t) {
            var k = st.kugeln[best];
            var gx = px + dx * bt, gy = py + dy * bt;
            weg.push([gx, gy]);
            var nx = (k.x - gx) / (2 * R), ny = (k.y - gy) / (2 * R);
            var cos = dx * nx + dy * ny;
            var tx = dx - cos * nx, ty = dy - cos * ny, tl = Math.sqrt(tx * tx + ty * ty) || 1;
            ergebnis.geist = [gx, gy];
            ergebnis.kugel = k.n;
            ergebnis.kugelRichtung = [nx, ny, cos];                 // Länge ~ Anteil der übertragenen Wucht
            // wie weit die getroffene Kugel frei läuft (bis zur nächsten Kugel oder Bande)
            var frei = strahlBande(k.x, k.y, nx, ny).t;
            st.kugeln.forEach(function (o) {
                if (o.drin || o === k || o.n === 0) return;
                var to = strahlKugel(k.x, k.y, nx, ny, o);
                if (to > 0 && to < frei) frei = to;
            });
            ergebnis.kugelFrei = frei;
            ergebnis.weissRichtung = [tx / tl, ty / tl, Math.sqrt(Math.max(0, 1 - cos * cos))];
            if (sprung === 0) {
                var z = ziel(st, st.dran);
                var g = gruppeVon(k.n);
                ergebnis.erlaubt = st.modus === "training" || st.anstoss || z === "offen" && g !== "acht" ||
                    z === "acht" && g === "acht" || z === g;
            }
            return ergebnis;
        }
        px += dx * bd.t; py += dy * bd.t;
        weg.push([px, py]);
        if (bd.nx !== 0) dx = -dx; else dy = -dy;
    }
    return ergebnis;
}

// ---- Computergegner ------------------------------------------------------------------------------

function wegFrei(st, ax, ay, bx, by, ohne) {
    var dx = bx - ax, dy = by - ay, len = Math.sqrt(dx * dx + dy * dy);
    if (len < 1) return true;
    dx /= len; dy /= len;
    return st.kugeln.every(function (k) {
        if (k.drin || ohne.indexOf(k.n) >= 0) return true;
        var fx = k.x - ax, fy = k.y - ay, t = fx * dx + fy * dy;
        if (t < 0 || t > len) return true;
        var qx = fx - t * dx, qy = fy - t * dy;
        return qx * qx + qy * qy > 4 * R * R * 0.98;
    });
}

// Bester Stoß: für jede erlaubte Kugel und jede Tasche den Geisterkugel-Winkel prüfen
function computerStoss(st, rand) {
    rand = rand || Math.random;
    var w = weisse(st);
    var z = ziel(st, st.dran);
    var kandidaten = st.kugeln.filter(function (k) {
        if (k.drin || k.n === 0) return false;
        var g = gruppeVon(k.n);
        return z === "offen" ? g !== "acht" : z === "acht" ? g === "acht" : g === z;
    });
    var best = null;
    kandidaten.forEach(function (k) {
        TASCHEN.forEach(function (T) {
            var tx = Math.max(R, Math.min(W - R, T.x)), ty = Math.max(R, Math.min(H - R, T.y));
            var ox = tx - k.x, oy = ty - k.y, ol = Math.sqrt(ox * ox + oy * oy);
            if (ol < 1) return;
            ox /= ol; oy /= ol;
            var gx = k.x - ox * 2 * R, gy = k.y - oy * 2 * R;          // Geisterkugel
            var cx = gx - w.x, cy = gy - w.y, cl = Math.sqrt(cx * cx + cy * cy);
            if (cl < 1) return;
            var cut = (cx * ox + cy * oy) / cl;                       // cos des Schnittwinkels
            if (cut < 0.25) return;                                   // zu dünn
            if (!wegFrei(st, w.x, w.y, gx, gy, [0, k.n])) return;
            if (!wegFrei(st, k.x, k.y, tx, ty, [k.n])) return;
            // Mittentaschen nur bei flachem Einlaufwinkel
            if (T.x === 500 && Math.abs(oy) < 0.55) return;
            var wert = cut * cut * 3 - (cl + ol) / 900;
            if (!best || wert > best.wert) {
                var noetig = (cl + ol * 1.6) / 1100 + 0.18;
                best = { wert: wert, winkel: Math.atan2(cy, cx), kraft: Math.min(0.95, noetig / Math.max(0.35, cut)), kugel: k.n };
            }
        });
    });
    if (!best) {
        // kein sicherer Stoß: die nächste erlaubte Kugel kräftig anspielen
        var naechste = null, nd = 1e9;
        kandidaten.forEach(function (k) {
            var d = Math.pow(k.x - w.x, 2) + Math.pow(k.y - w.y, 2);
            if (d < nd && wegFrei(st, w.x, w.y, k.x, k.y, [0, k.n])) { nd = d; naechste = k; }
        });
        var zielK = naechste || kandidaten[0] || st.kugeln.filter(function (k) { return !k.drin && k.n !== 0; })[0];
        best = { winkel: Math.atan2(zielK.y - w.y, zielK.x - w.x), kraft: 0.6, kugel: zielK.n };
    }
    if (st.anstoss) best = { winkel: Math.atan2(H / 2 - w.y + (rand() - 0.5) * 6, FUSS_X - w.x), kraft: 1, kugel: 1 };
    var streuung = [0.05, 0.018, 0.005][st.stufe] || 0.018;
    best.winkel += (rand() - 0.5) * 2 * streuung;
    best.kraft = Math.max(0.15, Math.min(1, best.kraft * (1 + (rand() - 0.5) * streuung * 4)));
    return best;
}

// Wo legt der Computer die Weiße hin (Kugel in der Hand)? Möglichst gerade hinter eine eigene Kugel.
function computerLegen(st, rand) {
    rand = rand || Math.random;
    var z = ziel(st, st.dran);
    var k = st.kugeln.filter(function (x) {
        if (x.drin || x.n === 0) return false;
        var g = gruppeVon(x.n);
        return z === "offen" ? g !== "acht" : z === "acht" ? g === "acht" : g === z;
    })[0];
    if (k) {
        for (var v = 0; v < 40; v++) {
            var T = TASCHEN[Math.floor(rand() * TASCHEN.length)];
            var ox = k.x - T.x, oy = k.y - T.y, ol = Math.sqrt(ox * ox + oy * oy) || 1;
            var d = 80 + rand() * 120;
            var x = k.x + ox / ol * d, y = k.y + oy / ol * d;
            if (legenErlaubt(st, x, y)) { weisseLegen(st, x, y); return; }
        }
    }
    for (var i = 0; i < 200; i++) {
        var px = R + rand() * (W - 2 * R), py = R + rand() * (H - 2 * R);
        if (weisseLegen(st, px, py)) return;
    }
}
