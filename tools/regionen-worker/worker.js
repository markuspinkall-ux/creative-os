// Gibeon OS – Sammelstelle „Regionen“ (Cloudflare Worker + KV)
//
// POST /melden   {"land": "DE", "monat": "2026-11", "neu": true}
//                Gibeon OS meldet – nur mit Zustimmung – einmal im Monat sein Land.
//                Gespeichert werden nur Zähler je Land. Keine IP, keine Kennung.
// POST /online   {"land": "DE"}
//                „Ich bin an“ – nur mit Zustimmung, alle 15 Minuten. Gezählt wird je 15-Minuten-Fenster
//                und Land; weil jeder PC einmal pro Fenster meldet, ergibt das ohne Kennung, wie viele
//                PCs gerade laufen. Nichts sonst wird gespeichert; Fenster älter als 2 Tage fliegen raus.
// GET  /zahlen   Authorization: Bearer <SCHLUESSEL>
//                → {"installationen": {"DE": 12}, "monat": "2026-11", "aktiv": {"DE": 9},
//                   "online": {"jetzt": {"DE": 2}, "verlauf": [[1766345400000, 3], …]}}
//                Nur für das Entwickler-Widget (Schlüssel als Secret SCHLUESSEL hinterlegt).
//
// Bindungen: KV-Namespace „ZAHLEN“, Durable Object „ONLINE“ (SQLite, kostenlos), Secret „SCHLUESSEL“.

const LAND = /^[A-Z]{2}$/;
const MONAT = /^20\d\d-(0[1-9]|1[0-2])$/;
const FENSTER_MS = 15 * 60 * 1000;
const VERLAUF = 96;                 // 24 Stunden
const AUFHEBEN = 2 * VERLAUF;       // 2 Tage

// Online-Zähler: ein einziges Durable Object (SQLite) – zählt ohne Verluste, auch wenn viele PCs
// gleichzeitig melden (KV kann das nicht und erlaubt kostenlos nur 1.000 Schreibvorgänge am Tag).
export class Online {
  constructor(ctx, env) {
    this.sql = ctx.storage.sql;
    this.sql.exec("CREATE TABLE IF NOT EXISTS online (fenster INTEGER, land TEXT, n INTEGER, PRIMARY KEY (fenster, land))");
  }
  async fetch(request) {
    const url = new URL(request.url);
    const jetzt = Math.floor(Date.now() / FENSTER_MS);
    if (request.method === "POST" && url.pathname === "/ping") {
      const land = await request.text();
      if (!LAND.test(land)) return json({ fehler: "ungültig" }, 400);
      this.sql.exec("INSERT INTO online (fenster, land, n) VALUES (?, ?, 1) ON CONFLICT (fenster, land) DO UPDATE SET n = n + 1",
        jetzt, land);
      if (Math.random() < 0.02) this.sql.exec("DELETE FROM online WHERE fenster < ?", jetzt - AUFHEBEN);
      return json({ ok: true });
    }
    if (url.pathname === "/stand") {
      const zeilen = this.sql.exec("SELECT fenster, land, n FROM online WHERE fenster > ?", jetzt - VERLAUF - 1).toArray();
      // „jetzt“: das letzte volle Fenster – oder das laufende, wenn dort schon mehr gemeldet haben
      const fenster = (f) => Object.fromEntries(zeilen.filter((z) => z.fenster === f).map((z) => [z.land, z.n]));
      const summe = (o) => Object.values(o).reduce((a, b) => a + b, 0);
      const voll = fenster(jetzt - 1), laufend = fenster(jetzt);
      const verlauf = [];
      for (let f = jetzt - VERLAUF; f < jetzt; f++) verlauf.push([f * FENSTER_MS, summe(fenster(f))]);
      return json({ jetzt: summe(laufend) > summe(voll) ? laufend : voll, verlauf });
    }
    return json({ fehler: "unbekannt" }, 404);
  }
}

function online(env) {
  return env.ONLINE.get(env.ONLINE.idFromName("alle"));
}

async function plusEins(env, key) {
  const n = parseInt((await env.ZAHLEN.get(key)) || "0", 10) || 0;
  await env.ZAHLEN.put(key, String(n + 1));
}

async function liste(env, prefix) {
  const out = {};
  let cursor;
  do {
    const page = await env.ZAHLEN.list({ prefix, cursor });
    for (const k of page.keys) {
      out[k.name.slice(prefix.length)] = parseInt((await env.ZAHLEN.get(k.name)) || "0", 10) || 0;
    }
    cursor = page.list_complete ? undefined : page.cursor;
  } while (cursor);
  return out;
}

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "POST" && url.pathname === "/melden") {
      const text = await request.text();
      if (text.length > 200) return json({ fehler: "zu groß" }, 413);
      let d;
      try { d = JSON.parse(text); } catch { return json({ fehler: "kein JSON" }, 400); }
      const land = String(d.land || "").toUpperCase();
      const monat = String(d.monat || "");
      if (!LAND.test(land) || !MONAT.test(monat)) return json({ fehler: "ungültig" }, 400);
      if (d.neu === true) await plusEins(env, `inst:${land}`);
      await plusEins(env, `aktiv:${monat}:${land}`);
      return json({ ok: true });
    }

    if (request.method === "POST" && url.pathname === "/online") {
      if (!env.ONLINE) return json({ fehler: "nicht eingerichtet" }, 503);
      const text = await request.text();
      if (text.length > 100) return json({ fehler: "zu groß" }, 413);
      let d;
      try { d = JSON.parse(text); } catch { return json({ fehler: "kein JSON" }, 400); }
      const land = String(d.land || "").toUpperCase();
      if (!LAND.test(land)) return json({ fehler: "ungültig" }, 400);
      return online(env).fetch(new Request("https://online/ping", { method: "POST", body: land }));
    }

    if (request.method === "GET" && url.pathname === "/zahlen") {
      const auth = request.headers.get("Authorization") || "";
      if (!env.SCHLUESSEL || auth !== `Bearer ${env.SCHLUESSEL}`) return json({ fehler: "kein Zugang" }, 401);
      const jetzt = new Date();
      const monat = url.searchParams.get("monat")
        || `${jetzt.getUTCFullYear()}-${String(jetzt.getUTCMonth() + 1).padStart(2, "0")}`;
      if (!MONAT.test(monat)) return json({ fehler: "ungültig" }, 400);
      let stand = null;
      if (env.ONLINE) {
        try { stand = await (await online(env).fetch(new Request("https://online/stand"))).json(); }
        catch (e) { stand = { fehler: String(e && e.message || e).slice(0, 200) }; }
      }
      return json({
        installationen: await liste(env, "inst:"),
        monat,
        aktiv: await liste(env, `aktiv:${monat}:`),
        online: stand,
      });
    }

    return json({ dienst: "Gibeon OS Regionen" }, 404);
  },
};
