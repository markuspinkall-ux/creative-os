.pragma library
// Solitaire (Klondike) – Spielregeln ohne Qt, damit sie sich auch mit Node prüfen lassen.
//
// Karte: { id: 0–51, suit: 0–3 (♠ ♥ ♦ ♣), rank: 1–13 (Ass … König), up: true/false }
// Stand:  { stock: [ids], waste: [ids], found: [[ids] ×4], tab: [[ids] ×7], cards: [Karte ×52],
//           draw: 1|3, score, moves, passes }
// Stapel-Kennung: "stock", "waste", "f0"…"f3", "t0"…"t6"

var SUITS = ["♠", "♥", "♦", "♣"];
var RANKS = ["", "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"];

function isRed(card) { return card.suit === 1 || card.suit === 2; }

// Zufall mit Startwert (für Tests wiederholbar)
function rng(seed) {
    var s = (seed >>> 0) || 1;
    return function () {
        s ^= s << 13; s >>>= 0;
        s ^= s >>> 17;
        s ^= s << 5; s >>>= 0;
        return s / 4294967296;
    };
}

function newGame(draw, seed) {
    var rand = rng(seed === undefined ? Math.floor(Math.random() * 4294967295) : seed);
    var cards = [];
    for (var i = 0; i < 52; i++)
        cards.push({ id: i, suit: Math.floor(i / 13), rank: i % 13 + 1, up: false });
    var order = [];
    for (i = 0; i < 52; i++) order.push(i);
    for (i = 51; i > 0; i--) {
        var j = Math.floor(rand() * (i + 1));
        var t = order[i]; order[i] = order[j]; order[j] = t;
    }
    var st = { stock: [], waste: [], found: [[], [], [], []], tab: [[], [], [], [], [], [], []],
               cards: cards, draw: draw === 3 ? 3 : 1, score: 0, moves: 0, passes: 0 };
    var n = 0;
    for (var col = 0; col < 7; col++) {
        for (var k = 0; k <= col; k++) {
            var id = order[n++];
            st.tab[col].push(id);
            cards[id].up = (k === col);
        }
    }
    while (n < 52) st.stock.push(order[n++]);
    return st;
}

function clone(st) { return JSON.parse(JSON.stringify(st)); }

function pile(st, name) {
    if (name === "stock") return st.stock;
    if (name === "waste") return st.waste;
    if (name.charAt(0) === "f") return st.found[+name.substring(1)];
    return st.tab[+name.substring(1)];
}

// Wo liegt Karte id? → { pile: "t3", index: 4 }
function locate(st, id) {
    var names = allPiles();
    for (var i = 0; i < names.length; i++) {
        var p = pile(st, names[i]);
        var idx = p.indexOf(id);
        if (idx >= 0) return { pile: names[i], index: idx };
    }
    return null;
}

function allPiles() {
    return ["stock", "waste", "f0", "f1", "f2", "f3", "t0", "t1", "t2", "t3", "t4", "t5", "t6"];
}

// Welche Karten nimmt man mit, wenn man Karte id greift? (leer = nicht greifbar)
function grab(st, id) {
    var at = locate(st, id);
    if (!at || at.pile === "stock") return [];
    var p = pile(st, at.pile);
    var c = st.cards[id];
    if (!c.up) return [];
    if (at.pile === "waste" || at.pile.charAt(0) === "f")
        return at.index === p.length - 1 ? [id] : [];
    return p.slice(at.index);       // Tableau: die Karte und alles darauf
}

function canDrop(st, ids, target) {
    if (!ids.length || target === "stock" || target === "waste") return false;
    var first = st.cards[ids[0]];
    var dst = pile(st, target);
    var from = locate(st, ids[0]);
    if (from && from.pile === target) return false;
    if (target.charAt(0) === "f") {
        if (ids.length !== 1) return false;
        if (!dst.length) return first.rank === 1;
        var top = st.cards[dst[dst.length - 1]];
        return top.suit === first.suit && first.rank === top.rank + 1;
    }
    if (!dst.length) return first.rank === 13;
    var under = st.cards[dst[dst.length - 1]];
    return under.up && isRed(under) !== isRed(first) && first.rank === under.rank - 1;
}

// Zug ausführen (vorher canDrop prüfen). Gibt die Punkte-Änderung zurück.
function move(st, ids, target) {
    var from = locate(st, ids[0]);
    var src = pile(st, from.pile);
    src.splice(from.index, ids.length);
    var dst = pile(st, target);
    for (var i = 0; i < ids.length; i++) dst.push(ids[i]);
    var pts = 0;
    var toF = target.charAt(0) === "f", fromF = from.pile.charAt(0) === "f";
    if (from.pile === "waste") pts += toF ? 10 : 5;
    else if (from.pile.charAt(0) === "t" && toF) pts += 10;
    else if (fromF && target.charAt(0) === "t") pts -= 15;
    // aufgedeckte Karte darunter umdrehen
    if (from.pile.charAt(0) === "t" && src.length && !st.cards[src[src.length - 1]].up) {
        st.cards[src[src.length - 1]].up = true;
        pts += 5;
    }
    st.moves++;
    st.score = Math.max(0, st.score + pts);
    return pts;
}

// Klick auf den Talon: Karten aufdecken oder (leer) den Ablagestapel zurücklegen
function drawCards(st) {
    if (st.stock.length) {
        var n = Math.min(st.draw, st.stock.length);
        for (var i = 0; i < n; i++) {
            var id = st.stock.pop();
            st.cards[id].up = true;
            st.waste.push(id);
        }
        st.moves++;
        return true;
    }
    if (!st.waste.length) return false;
    while (st.waste.length) {
        var w = st.waste.pop();
        st.cards[w].up = false;
        st.stock.push(w);
    }
    st.passes++;
    // wie bei Windows: Zurücklegen kostet Punkte (bei 3 Karten erst nach drei Runden)
    if (st.draw === 1) st.score = Math.max(0, st.score - 100);
    else if (st.passes > 3) st.score = Math.max(0, st.score - 20);
    st.moves++;
    return true;
}

// Bestes Ziel in der Ablage (Doppelklick) – oder ""
function foundationTarget(st, id) {
    var ids = grab(st, id);
    if (ids.length !== 1) return "";
    for (var f = 0; f < 4; f++)
        if (canDrop(st, ids, "f" + f)) return "f" + f;
    return "";
}

// Ziel für einen Klick (wie Doppelklick, sonst passender Tableau-Stapel)
function bestTarget(st, id) {
    var f = foundationTarget(st, id);
    if (f) return f;
    var ids = grab(st, id);
    if (!ids.length) return "";
    var from = locate(st, id);
    for (var t = 0; t < 7; t++) {
        var name = "t" + t;
        if (name === from.pile) continue;
        // König von einem leeren Platz zum nächsten zu schieben bringt nichts
        if (st.cards[ids[0]].rank === 13 && from.pile.charAt(0) === "t" && from.index === 0 && !pile(st, name).length) continue;
        if (canDrop(st, ids, name)) return name;
    }
    return "";
}

// Ein sinnvoller Zug als Tipp: { ids, target } oder { draw: true } oder null
function hint(st) {
    var i, t, ids, id, target;
    // 1. etwas in die Ablage
    var tops = [];
    if (st.waste.length) tops.push(st.waste[st.waste.length - 1]);
    for (t = 0; t < 7; t++) if (st.tab[t].length) tops.push(st.tab[t][st.tab[t].length - 1]);
    for (i = 0; i < tops.length; i++) {
        target = foundationTarget(st, tops[i]);
        if (target) return { ids: [tops[i]], target: target };
    }
    // 2. Tableau-Folgen umlegen, wenn dadurch eine verdeckte Karte frei wird oder ein Platz leer
    for (t = 0; t < 7; t++) {
        var p = st.tab[t];
        for (i = 0; i < p.length; i++) {
            id = p[i];
            if (!st.cards[id].up) continue;
            if (i === 0 && st.cards[id].rank === 13) break;      // König liegt schon unten
            ids = p.slice(i);
            for (var d = 0; d < 7; d++) {
                if (d !== t && canDrop(st, ids, "t" + d)) return { ids: ids, target: "t" + d };
            }
            break;          // nur die unterste offene Karte einer Spalte lohnt sich
        }
    }
    // 3. Karte vom Ablagestapel ins Tableau
    if (st.waste.length) {
        id = st.waste[st.waste.length - 1];
        for (t = 0; t < 7; t++) if (canDrop(st, [id], "t" + t)) return { ids: [id], target: "t" + t };
    }
    // 4. Talon
    if (st.stock.length || st.waste.length) return { draw: true };
    return null;
}

function won(st) {
    return st.found[0].length + st.found[1].length + st.found[2].length + st.found[3].length === 52;
}

// Alles offen, Talon leer → der Rest geht von allein
function canAutoFinish(st) {
    if (won(st) || st.stock.length || st.waste.length) return false;
    for (var t = 0; t < 7; t++)
        for (var i = 0; i < st.tab[t].length; i++)
            if (!st.cards[st.tab[t][i]].up) return false;
    return true;
}

// Nächster Zug fürs automatische Beenden: { ids, target } oder null
function autoStep(st) {
    var best = null;
    for (var t = 0; t < 7; t++) {
        var p = st.tab[t];
        if (!p.length) continue;
        var id = p[p.length - 1];
        var f = foundationTarget(st, id);
        if (f && (!best || st.cards[id].rank < st.cards[best.ids[0]].rank)) best = { ids: [id], target: f };
    }
    return best;
}

// Zeitbonus wie bei Windows (nur bei Spielen über 30 Sekunden)
function timeBonus(seconds) {
    return seconds > 30 ? Math.floor(700000 / seconds) : 0;
}
