// Probe für tools/regionen-worker/worker.js mit nachgebautem KV
import worker, { Online } from "../tools/regionen-worker/worker.js";
const store = new Map();
// nachgebautes SQLite des Durable Objects (nur die Befehle, die der Worker benutzt)
const rows = [];
const sql = {
  exec(q, ...a) {
    if (q.startsWith("CREATE")) return { toArray: () => [] };
    if (q.startsWith("INSERT")) {
      const r = rows.find((x) => x.fenster === a[0] && x.land === a[1]);
      if (r) r.n += 1; else rows.push({ fenster: a[0], land: a[1], n: 1 });
      return { toArray: () => [] };
    }
    if (q.startsWith("DELETE")) { for (let i = rows.length - 1; i >= 0; i--) if (rows[i].fenster < a[0]) rows.splice(i, 1); return { toArray: () => [] }; }
    if (q.startsWith("SELECT")) return { toArray: () => rows.filter((x) => x.fenster > a[0]).map((x) => ({ ...x })) };
    throw new Error("unbekannt: " + q);
  },
};
let onlineObj;
const env = {
  SCHLUESSEL: "geheim",
  ZAHLEN: {
    get: async (k) => store.get(k) ?? null,
    put: async (k, v) => { store.set(k, v); },
    list: async ({ prefix }) => ({ keys: [...store.keys()].filter((k) => k.startsWith(prefix)).map((name) => ({ name })), list_complete: true }),
  },
};
env.ONLINE = { idFromName: () => "alle", get: () => (onlineObj ??= new Online({ storage: { sql } }, env)) };
const post = (b) => worker.fetch(new Request("https://x/melden", { method: "POST", body: JSON.stringify(b) }), env);
const ok = (c, m) => { if (!c) { console.error("FEHLER:", m); process.exit(1); } };
ok((await post({ land: "DE", monat: "2026-11", neu: true })).status === 200, "melden");
ok((await post({ land: "de", monat: "2026-11", neu: false })).status === 200, "klein geschrieben");
ok((await post({ land: "AT", monat: "2026-11", neu: true })).status === 200, "AT");
ok((await post({ land: "Deutschland", monat: "2026-11" })).status === 400, "ungültiges Land");
ok((await post({ land: "DE", monat: "11/2026" })).status === 400, "ungültiger Monat");
ok((await worker.fetch(new Request("https://x/zahlen?monat=2026-11"), env)).status === 401, "ohne Schlüssel");
const r = await worker.fetch(new Request("https://x/zahlen?monat=2026-11", { headers: { Authorization: "Bearer geheim" } }), env);
const d = await r.json();
ok(d.installationen.DE === 1 && d.installationen.AT === 1, JSON.stringify(d));
ok(d.aktiv.DE === 2 && d.aktiv.AT === 1, JSON.stringify(d));
ok(![...store.keys()].some((k) => /\d+\.\d+\.\d+\.\d+/.test(k)), "keine IP");
ok(d.online && Object.keys(d.online.jetzt).length === 0 && d.online.verlauf.length === 96, "online leer");
// drei PCs melden „ich bin an“ (zwei in DE, einer in AT); ein ungültiger wird abgelehnt
const ping = (b) => worker.fetch(new Request("https://x/online", { method: "POST", body: JSON.stringify(b) }), env);
ok((await ping({ land: "DE" })).status === 200, "online DE");
ok((await ping({ land: "de" })).status === 200, "online de");
ok((await ping({ land: "AT" })).status === 200, "online AT");
ok((await ping({ land: "XYZ" })).status === 400, "online ungültig");
ok((await ping({ land: "DE", id: "x".repeat(200) })).status === 413, "online zu groß");
// ein Fenster früher melden zwei PCs – das zählt für den Verlauf
const jetzt = Math.floor(Date.now() / (15 * 60 * 1000));
rows.push({ fenster: jetzt - 1, land: "DE", n: 2 });
const d2 = await (await worker.fetch(new Request("https://x/zahlen?monat=2026-11", { headers: { Authorization: "Bearer geheim" } }), env)).json();
ok(d2.online.jetzt.DE === 2 && d2.online.jetzt.AT === 1, "jetzt online " + JSON.stringify(d2.online.jetzt));
ok(d2.online.verlauf[95][1] === 2, "Verlauf letztes volles Fenster " + JSON.stringify(d2.online.verlauf.slice(-2)));
ok(!rows.some((r) => Object.keys(r).some((k) => !["fenster", "land", "n"].includes(k))), "nur Fenster, Land, Anzahl");
console.log("Regionen-Worker: in Ordnung", JSON.stringify({ ...d2, online: { jetzt: d2.online.jetzt } }));
