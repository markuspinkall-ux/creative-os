.pragma library
// Die Kurse mit je 9 Bahnen. Spielfeld 880 × 600 (große Bahnen: eigenes groesse: [B, H]), Bande als Vieleck.
// Die Bahnen werden in tests/test_minigolf.py mit Probeschlägen auf Lösbarkeit geprüft.

function R(x, y, w, h) { return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]; }
function wand(x, y, w, h) { return { t: "wand", punkte: R(x, y, w, h) }; }

var GARTEN = {
    id: "garten", name: "Blütengarten", stufe: "Leicht", reibung: 1,
    text: "Windmühlen, Sand und ein Teich – zum Einspielen",
    farben: { rasen1: "#c3ecd3", rasen2: "#9fd8b8", bande: "#ffffff", grund: "#f4f5fb" },
    bahnen: [
        { name: "Geradeaus", par: 2, rand: R(110, 210, 660, 180), abschlag: [180, 300], loch: [700, 300], teile: [] },
        { name: "Der Pilz", par: 2, rand: R(110, 190, 660, 220), abschlag: [180, 300], loch: [700, 300],
          teile: [{ t: "pilz", x: 440, y: 300, r: 26 }, { t: "pilz", x: 560, y: 245, r: 14 }, { t: "pilz", x: 560, y: 355, r: 14 }] },
        { name: "Um die Ecke", par: 3,
          rand: [[100, 100], [500, 100], [500, 300], [780, 300], [780, 520], [380, 520], [380, 240], [100, 240]],
          abschlag: [160, 170], loch: [700, 450], teile: [{ t: "sand", x: 600, y: 470, rx: 60, ry: 34 }] },
        { name: "Windmühle", par: 3, rand: R(100, 190, 680, 220), abschlag: [160, 300], loch: [720, 300],
          teile: [wand(420, 190, 40, 70), wand(420, 340, 40, 70), { t: "muehle", x: 440, y: 300, l: 150, w: 14, tempo: 0.22 }] },
        { name: "Kehrtwende", par: 3,
          rand: [[100, 100], [780, 100], [780, 500], [100, 500], [100, 330], [620, 330], [620, 270], [100, 270]],
          abschlag: [160, 185], loch: [170, 415], teile: [{ t: "pilz", x: 700, y: 300, r: 18 }] },
        { name: "Zickzack", par: 3, rand: R(100, 120, 680, 360), abschlag: [150, 420], loch: [730, 180],
          teile: [wand(280, 120, 30, 230), wand(450, 250, 30, 230), wand(620, 120, 30, 230)] },
        { name: "Seerose", par: 3, rand: R(100, 120, 680, 360), abschlag: [160, 300], loch: [720, 300],
          teile: [{ t: "wasser", x: 470, y: 300, rx: 120, ry: 90 }, { t: "pilz", x: 470, y: 160, r: 12 }, { t: "pilz", x: 470, y: 440, r: 12 }] },
        { name: "Doppelmühle", par: 3, rand: R(90, 200, 700, 200), abschlag: [150, 300], loch: [730, 300],
          teile: [{ t: "muehle", x: 330, y: 300, l: 170, w: 14, tempo: 0.2 }, { t: "muehle", x: 560, y: 300, l: 170, w: 14, tempo: -0.27 },
                  { t: "sand", x: 445, y: 300, rx: 40, ry: 60 }] },
        { name: "Schlangenweg", par: 4,
          rand: [[80, 80], [800, 80], [800, 320], [300, 320], [300, 380], [800, 380], [800, 540], [80, 540], [80, 260], [580, 260], [580, 200], [80, 200]],
          abschlag: [130, 140], loch: [140, 470],
          teile: [{ t: "muehle", x: 690, y: 290, l: 90, w: 12, tempo: 0.25 }, { t: "sand", x: 450, y: 470, rx: 70, ry: 34 },
                  { t: "pilz", x: 200, y: 330, r: 12 }] },
    ]
};

var STRAND = {
    id: "strand", name: "Strand", stufe: "Mittel", reibung: 1.15,
    text: "Dünen bremsen, Wellen schieben den Ball hin und her",
    farben: { rasen1: "#f8e7c4", rasen2: "#efd29c", bande: "#ffffff", grund: "#eaf7fb" },
    bahnen: [
        { name: "Sandkasten", par: 2, rand: R(110, 210, 660, 180), abschlag: [180, 300], loch: [700, 300],
          teile: [{ t: "sand", x: 440, y: 300, rx: 70, ry: 40 }] },
        { name: "Brandung", par: 3, rand: R(110, 160, 660, 280), abschlag: [180, 300], loch: [700, 300],
          teile: [{ t: "welle", x: 330, y: 160, w: 220, h: 280, fx: 0, fy: 520, takt: 2.4 }] },
        { name: "Muschelweg", par: 3, rand: [[90, 120], [520, 120], [520, 260], [790, 260], [790, 480], [90, 480]],
          abschlag: [150, 400], loch: [720, 330],
          teile: [{ t: "pilz", x: 300, y: 300, r: 22 }, { t: "pilz", x: 430, y: 380, r: 18 }, { t: "sand", x: 600, y: 420, rx: 70, ry: 30 }] },
        { name: "Ebbe und Flut", par: 3, rand: R(100, 140, 680, 320), abschlag: [160, 300], loch: [720, 300],
          teile: [{ t: "welle", x: 260, y: 140, w: 180, h: 320, fx: 600, fy: 0, takt: 2.0 },
                  { t: "welle", x: 470, y: 140, w: 160, h: 320, fx: -600, fy: 0, takt: 2.0 }] },
        { name: "Die Lagune", par: 3, rand: R(90, 110, 700, 380), abschlag: [150, 300], loch: [730, 300],
          teile: [{ t: "wasser", x: 440, y: 230, rx: 160, ry: 70 }, { t: "wasser", x: 440, y: 395, rx: 160, ry: 40 }] },
        { name: "Strandkorb", par: 3, rand: R(100, 120, 680, 360), abschlag: [160, 420], loch: [720, 190],
          teile: [wand(330, 120, 140, 180), { t: "sand", x: 600, y: 380, rx: 80, ry: 50 }, { t: "pilz", x: 560, y: 220, r: 16 }] },
        { name: "Leuchtturm", par: 3, rand: R(90, 180, 700, 240), abschlag: [150, 300], loch: [730, 300],
          teile: [{ t: "muehle", x: 440, y: 300, l: 200, w: 16, tempo: 0.18 }, { t: "welle", x: 560, y: 180, w: 120, h: 240, fx: 0, fy: 420, takt: 1.8 }] },
        { name: "Dünenkamm", par: 4,
          rand: [[80, 100], [800, 100], [800, 500], [520, 500], [520, 260], [360, 260], [360, 500], [80, 500]],
          abschlag: [150, 440], loch: [730, 440],
          teile: [{ t: "sand", x: 440, y: 170, rx: 70, ry: 45 }, { t: "sand", x: 220, y: 250, rx: 60, ry: 40 }, { t: "pilz", x: 660, y: 260, r: 16 }] },
        { name: "Sturmflut", par: 4, rand: R(80, 100, 720, 400), abschlag: [140, 440], loch: [740, 160],
          teile: [{ t: "welle", x: 260, y: 100, w: 360, h: 400, fx: 380, fy: -380, takt: 2.6 },
                  { t: "wasser", x: 420, y: 300, rx: 70, ry: 60 }, { t: "pilz", x: 640, y: 300, r: 18 }] },
    ]
};

var EIS = {
    id: "eis", name: "Eiswelt", stufe: "Schwer", reibung: 0.3,
    text: "Glatt wie Glas – der Ball rutscht fast ewig weiter",
    farben: { rasen1: "#e4f2ff", rasen2: "#c6e0fb", bande: "#ffffff", grund: "#f1f6ff" },
    bahnen: [
        { name: "Spiegelglatt", par: 2, rand: R(110, 210, 660, 180), abschlag: [180, 300], loch: [700, 300],
          teile: [{ t: "schnee", x: 640, y: 300, rx: 80, ry: 70 }] },
        { name: "Schneeball", par: 2, rand: R(110, 190, 660, 220), abschlag: [180, 300], loch: [700, 300],
          teile: [{ t: "pilz", x: 440, y: 300, r: 24 }, { t: "schnee", x: 660, y: 300, rx: 70, ry: 80 }] },
        { name: "Eisbahn", par: 3, rand: [[100, 100], [500, 100], [500, 300], [780, 300], [780, 520], [380, 520], [380, 240], [100, 240]],
          abschlag: [160, 170], loch: [700, 450], teile: [{ t: "schnee", x: 700, y: 450, rx: 70, ry: 50 }] },
        { name: "Eisblöcke", par: 3, rand: R(100, 140, 680, 320), abschlag: [160, 300], loch: [720, 300],
          teile: [wand(300, 140, 40, 120), wand(300, 340, 40, 120), wand(520, 220, 40, 160), { t: "schnee", x: 700, y: 300, rx: 60, ry: 80 }] },
        { name: "Pinguin", par: 3, rand: R(100, 120, 680, 360), abschlag: [160, 420], loch: [720, 190],
          teile: [{ t: "pilz", x: 330, y: 300, r: 20 }, { t: "pilz", x: 470, y: 220, r: 20 }, { t: "pilz", x: 560, y: 380, r: 20 },
                  { t: "schnee", x: 700, y: 200, rx: 70, ry: 60 }] },
        { name: "Eisloch", par: 3, rand: R(100, 120, 680, 360), abschlag: [160, 300], loch: [720, 300],
          teile: [{ t: "wasser", x: 440, y: 300, rx: 90, ry: 70 }, { t: "schnee", x: 690, y: 300, rx: 70, ry: 90 }] },
        { name: "Schneefräse", par: 3, rand: R(90, 200, 700, 200), abschlag: [150, 300], loch: [730, 300],
          teile: [{ t: "muehle", x: 440, y: 300, l: 170, w: 14, tempo: 0.3 }, { t: "schnee", x: 690, y: 300, rx: 80, ry: 80 }] },
        { name: "Gletscherspalte", par: 4,
          rand: [[100, 100], [780, 100], [780, 500], [100, 500], [100, 330], [620, 330], [620, 270], [100, 270]],
          abschlag: [160, 185], loch: [170, 415], teile: [{ t: "schnee", x: 700, y: 300, rx: 60, ry: 120 }, { t: "schnee", x: 200, y: 415, rx: 70, ry: 60 }] },
        { name: "Eispalast", par: 4, rand: R(80, 100, 720, 400), abschlag: [140, 440], loch: [740, 160],
          teile: [wand(260, 220, 40, 280), wand(480, 100, 40, 280), { t: "muehle", x: 630, y: 380, l: 140, w: 12, tempo: -0.22 },
                  { t: "schnee", x: 720, y: 170, rx: 60, ry: 60 }, { t: "schnee", x: 380, y: 300, rx: 60, ry: 60 }] },
    ]
};

var WELTRAUM = {
    id: "weltraum", name: "Weltraum", stufe: "Knifflig", reibung: 0.9,
    text: "Planeten ziehen den Ball mit ihrer Schwerkraft an",
    farben: { rasen1: "#2c3466", rasen2: "#1f2550", bande: "#c9b8f6", grund: "#151a36" },
    dunkel: true,
    bahnen: [
        { name: "Erste Umlaufbahn", par: 2, rand: R(110, 190, 660, 220), abschlag: [180, 300], loch: [700, 300],
          teile: [{ t: "planet", x: 440, y: 380, r: 22, g: 120 }] },
        { name: "Mondlandung", par: 3, rand: R(110, 150, 660, 300), abschlag: [180, 380], loch: [700, 220],
          teile: [{ t: "planet", x: 440, y: 300, r: 40, g: 260 }] },
        { name: "Ringplanet", par: 3, rand: R(100, 120, 680, 360), abschlag: [160, 300], loch: [720, 300],
          teile: [{ t: "planet", x: 440, y: 300, r: 46, g: 300 }, { t: "pilz", x: 440, y: 160, r: 10 }, { t: "pilz", x: 440, y: 440, r: 10 }] },
        { name: "Wurmloch", par: 2, rand: R(100, 120, 680, 360), abschlag: [160, 420], loch: [720, 190],
          teile: [wand(400, 120, 40, 360), { t: "portal", x1: 330, y1: 300, x2: 520, y2: 300 }] },
        { name: "Doppelstern", par: 3, rand: R(100, 120, 680, 360), abschlag: [160, 300], loch: [720, 300],
          teile: [{ t: "planet", x: 380, y: 210, r: 30, g: 230 }, { t: "planet", x: 520, y: 390, r: 30, g: 230 }] },
        { name: "Schwarzes Loch", par: 3, rand: R(100, 120, 680, 360), abschlag: [160, 300], loch: [720, 300],
          teile: [{ t: "sog", x: 440, y: 300, r: 18, g: 260 }, { t: "planet", x: 440, y: 160, r: 16, g: 80 }] },
        { name: "Asteroidengürtel", par: 3, rand: R(90, 140, 700, 320), abschlag: [150, 300], loch: [730, 300],
          teile: [{ t: "pilz", x: 330, y: 240, r: 14 }, { t: "pilz", x: 360, y: 350, r: 18 }, { t: "pilz", x: 450, y: 290, r: 12 },
                  { t: "pilz", x: 520, y: 200, r: 16 }, { t: "pilz", x: 540, y: 390, r: 14 }, { t: "pilz", x: 620, y: 300, r: 12 }] },
        { name: "Raumstation", par: 3, rand: R(90, 180, 700, 240), abschlag: [150, 300], loch: [730, 300],
          teile: [{ t: "muehle", x: 440, y: 300, l: 180, w: 14, tempo: 0.24 }, { t: "planet", x: 620, y: 230, r: 18, g: 90 }] },
        { name: "Jolly Jupiter", par: 4, rand: R(80, 100, 720, 400), abschlag: [140, 440], loch: [740, 160],
          teile: [{ t: "planet", x: 440, y: 300, r: 60, g: 380 }, { t: "sog", x: 640, y: 420, r: 14, g: 150 },
                  { t: "portal", x1: 200, y1: 170, x2: 600, y2: 200 }] },
    ]
};

// Eine Bahn größer ziehen (für die großen Bahnen im Abenteuerpark)
function vergroessern(b, sx, sy, groesse) {
    function p(q) { return [80 + (q[0] - 80) * sx, 80 + (q[1] - 80) * sy]; }
    var m = Math.min(sx, sy);
    return { name: b.name, par: b.par + 1, groesse: groesse, rand: b.rand.map(p), abschlag: p(b.abschlag), loch: p(b.loch),
             teile: b.teile.map(function (o) {
                 var n = {}; for (var k in o) n[k] = o[k];
                 if (o.x !== undefined) { var q = p([o.x, o.y]); n.x = q[0]; n.y = q[1]; }
                 if (o.rx) { n.rx = o.rx * sx; n.ry = o.ry * sy; }
                 if (o.r) n.r = o.r * m;
                 if (o.l) n.l = o.l * m;
                 if (o.punkte) n.punkte = o.punkte.map(p);
                 return n;
             }) };
}

var PARK = {
    id: "park", name: "Abenteuerpark", stufe: "Riesig", reibung: 1, gross: true,
    text: "Neun große Bahnen über mehrere Bildschirme – die Kamera folgt dem Ball",
    farben: { rasen1: "#d6efc4", rasen2: "#ade0b2", bande: "#ffffff", grund: "#f3f2fb" },
    bahnen: [
        { name: "Die lange Gerade", par: 3, groesse: [1700, 700], rand: R(80, 220, 1540, 260), abschlag: [170, 350], loch: [1530, 350],
          teile: [{ t: "pilz", x: 620, y: 300, r: 18 }, { t: "pilz", x: 920, y: 405, r: 18 }, { t: "sand", x: 1220, y: 350, rx: 80, ry: 50 }] },
        { name: "Großes U", par: 4, groesse: [1400, 1000],
          rand: [[80, 80], [1320, 80], [1320, 920], [80, 920], [80, 640], [1060, 640], [1060, 360], [80, 360]],
          abschlag: [170, 220], loch: [170, 780],
          teile: [{ t: "muehle", x: 1190, y: 500, l: 200, w: 14, tempo: 0.2 }, { t: "sand", x: 620, y: 780, rx: 100, ry: 55 },
                  { t: "pilz", x: 620, y: 220, r: 20 }] },
        { name: "Seenplatte", par: 4, groesse: [1800, 1000], rand: R(80, 80, 1640, 840), abschlag: [180, 500], loch: [1620, 500],
          teile: [{ t: "wasser", x: 540, y: 500, rx: 140, ry: 220 }, { t: "wasser", x: 1000, y: 230, rx: 160, ry: 120 },
                  { t: "wasser", x: 1000, y: 770, rx: 160, ry: 120 }, { t: "wasser", x: 1390, y: 500, rx: 100, ry: 190 },
                  { t: "pilz", x: 1000, y: 500, r: 16 }] },
        { name: "Mühlental", par: 4, groesse: [1800, 700], rand: R(80, 150, 1640, 400), abschlag: [170, 350], loch: [1630, 350],
          teile: [wand(480, 150, 40, 140), wand(480, 410, 40, 140), { t: "muehle", x: 500, y: 350, l: 170, w: 14, tempo: 0.2 },
                  wand(880, 150, 40, 140), wand(880, 410, 40, 140), { t: "muehle", x: 900, y: 350, l: 170, w: 14, tempo: -0.24 },
                  wand(1280, 150, 40, 140), wand(1280, 410, 40, 140), { t: "muehle", x: 1300, y: 350, l: 170, w: 14, tempo: 0.28 }] },
        { name: "Brandung", par: 4, groesse: [1600, 1000], rand: R(80, 80, 1440, 840), abschlag: [180, 830], loch: [1420, 190],
          teile: [{ t: "welle", x: 430, y: 80, w: 300, h: 840, fx: 0, fy: 500, takt: 2.4 },
                  { t: "welle", x: 880, y: 80, w: 260, h: 840, fx: 0, fy: -520, takt: 2.0 },
                  { t: "sand", x: 1260, y: 620, rx: 100, ry: 60 }, { t: "pilz", x: 1250, y: 330, r: 16 }] },
        vergroessern(GARTEN.bahnen[8], 1.75, 1.8, [1420, 1000]),
        { name: "Portalsprung", par: 4, groesse: [1800, 1000], rand: R(80, 80, 1640, 840), abschlag: [200, 500], loch: [1600, 780],
          teile: [wand(880, 80, 40, 840), { t: "portal", x1: 720, y1: 500, x2: 1080, y2: 500 },
                  { t: "pilz", x: 560, y: 360, r: 16 }, { t: "pilz", x: 560, y: 640, r: 16 },
                  { t: "wasser", x: 1360, y: 340, rx: 130, ry: 100 }, { t: "pilz", x: 1380, y: 640, r: 18 }] },
        { name: "Sanddünen", par: 4, groesse: [1700, 900],
          rand: [[80, 80], [1000, 80], [1000, 480], [1620, 480], [1620, 820], [80, 820]], abschlag: [180, 180], loch: [1520, 660],
          teile: [{ t: "sand", x: 520, y: 460, rx: 200, ry: 120 }, { t: "sand", x: 1150, y: 690, rx: 110, ry: 70 },
                  { t: "pilz", x: 820, y: 250, r: 16 }, { t: "pilz", x: 300, y: 660, r: 16 }] },
        { name: "Großes Finale", par: 5, groesse: [2000, 1200], rand: R(80, 80, 1840, 1040), abschlag: [200, 1000], loch: [1800, 200],
          teile: [{ t: "wasser", x: 700, y: 520, rx: 220, ry: 160 }, { t: "muehle", x: 1120, y: 300, l: 220, w: 14, tempo: 0.2 },
                  { t: "welle", x: 1320, y: 480, w: 300, h: 380, fx: -420, fy: 0, takt: 2.2 }, { t: "sand", x: 1500, y: 960, rx: 120, ry: 60 },
                  { t: "pilz", x: 400, y: 620, r: 22 }, { t: "pilz", x: 1000, y: 820, r: 22 }, { t: "pilz", x: 1640, y: 420, r: 18 },
                  wand(1260, 700, 400, 40)] },
    ]
};
PARK.bahnen[5].name = "Riesenschlange";

var KURSE = [GARTEN, STRAND, EIS, WELTRAUM, PARK];
