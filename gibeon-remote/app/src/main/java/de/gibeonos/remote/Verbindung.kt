package de.gibeonos.remote

import android.content.Context
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.HttpURLConnection
import java.net.InetAddress
import java.net.URL
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/** Ein gekoppelter PC (aus dem QR-Code der Systemsteuerung). */
data class Pc(
    val id: String, val name: String, val geheimnis: String,
    val adressen: List<String>, val port: Int, val mac: String,
) {
    fun json(): JSONObject = JSONObject().put("id", id).put("name", name).put("geheimnis", geheimnis)
        .put("adressen", JSONArray(adressen)).put("port", port).put("mac", mac)

    companion object {
        fun aus(o: JSONObject): Pc {
            val a = o.optJSONArray("adressen") ?: JSONArray()
            return Pc(o.getString("id"), o.optString("name", "PC"), o.getString("geheimnis"),
                (0 until a.length()).map { a.getString(it) }, o.optInt("port", 47110), o.optString("mac", ""))
        }
    }
}

/** Der Gibeon-OS-Server für unterwegs (aus dem QR-Code im Server Center). */
data class Server(val url: String, val id: String, val geheimnis: String) {
    fun json(): JSONObject = JSONObject().put("url", url).put("id", id).put("geheimnis", geheimnis)

    companion object {
        fun aus(o: JSONObject) = Server(o.getString("url"), o.getString("id"), o.getString("geheimnis"))
    }
}

/** Antwort einer Anfrage: HTTP-Status (0 = keine Verbindung) und Inhalt. */
data class Antwort(val status: Int, val daten: JSONObject) {
    val ok get() = status in 200..299
}

object Code {
    const val PRAEFIX = "gibeon-remote:"

    /** QR-Code lesen: gibt ein JSON mit "typ" = "pc" oder "server" zurück, sonst null. */
    fun lies(text: String): JSONObject? {
        if (!text.startsWith(PRAEFIX)) return null
        return try {
            val roh = Base64.decode(text.removePrefix(PRAEFIX), Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)
            JSONObject(String(roh, Charsets.UTF_8))
        } catch (e: Exception) {
            null
        }
    }
}

class Speicher(ctx: Context) {
    private val prefs = ctx.getSharedPreferences("gibeon-remote", Context.MODE_PRIVATE)

    var pcs: List<Pc>
        get() {
            val a = JSONArray(prefs.getString("pcs", "[]"))
            return (0 until a.length()).mapNotNull { runCatching { Pc.aus(a.getJSONObject(it)) }.getOrNull() }
        }
        set(v) { prefs.edit().putString("pcs", JSONArray(v.map { it.json() }).toString()).apply() }

    var aktiv: String
        get() = prefs.getString("aktiv", "") ?: ""
        set(v) { prefs.edit().putString("aktiv", v).apply() }

    var server: Server?
        get() = prefs.getString("server", null)?.let { runCatching { Server.aus(JSONObject(it)) }.getOrNull() }
        set(v) { prefs.edit().apply { if (v == null) remove("server") else putString("server", v.json().toString()) }.apply() }

    /** Handy-Ebene in Gibeon Studio (Bereich „Kamera“). */
    var studio: String?
        get() = prefs.getString("studio", null)
        set(v) { prefs.edit().apply { if (v == null) remove("studio") else putString("studio", v) }.apply() }

    fun zuletzt(pc: String): Long = prefs.getLong("zuletzt-$pc", 0)
    fun merkeZuletzt(pc: String) { prefs.edit().putLong("zuletzt-$pc", System.currentTimeMillis()).apply() }

    fun pc(): Pc? { val l = pcs; return l.firstOrNull { it.id == aktiv } ?: l.firstOrNull() }

    fun speichere(pc: Pc) {
        pcs = pcs.filter { it.id != pc.id && !(it.mac.isNotEmpty() && it.mac == pc.mac) } + pc
        aktiv = pc.id
    }

    fun entferne(id: String) {
        pcs = pcs.filter { it.id != id }
        if (aktiv == id) aktiv = pcs.firstOrNull()?.id ?: ""
    }
}

object Netz {
    fun signatur(geheimnis: String, zeit: Long, methode: String, pfad: String, inhalt: ByteArray): String {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(geheimnis.toByteArray(), "HmacSHA256"))
        mac.update("$zeit\n${methode.uppercase()}\n$pfad\n".toByteArray())
        return mac.doFinal(inhalt).joinToString("") { "%02x".format(it) }
    }

    fun koepfe(id: String, geheimnis: String, methode: String, pfad: String, inhalt: ByteArray): Map<String, String> {
        val zeit = System.currentTimeMillis() / 1000
        return mapOf(
            "X-Gibeon-Remote-Geraet" to id,
            "X-Gibeon-Remote-Zeit" to zeit.toString(),
            "X-Gibeon-Remote-Signatur" to signatur(geheimnis, zeit, methode, pfad, inhalt),
        )
    }

    fun anfrage(url: String, methode: String, inhalt: ByteArray?, koepfe: Map<String, String>, zeit: Int): Antwort {
        return try {
            val c = URL(url).openConnection() as HttpURLConnection
            c.requestMethod = methode
            c.connectTimeout = zeit
            c.readTimeout = zeit + 4000
            c.instanceFollowRedirects = false
            c.setRequestProperty("Content-Type", "application/json")
            koepfe.forEach { (k, v) -> c.setRequestProperty(k, v) }
            if (inhalt != null && methode == "POST") {
                c.doOutput = true
                c.outputStream.use { it.write(inhalt) }
            }
            val status = c.responseCode
            val strom = if (status in 200..299) c.inputStream else c.errorStream
            val text = strom?.use { s ->
                val b = ByteArrayOutputStream(); s.copyTo(b); b.toString("UTF-8")
            } ?: "{}"
            c.disconnect()
            Antwort(status, runCatching { JSONObject(text) }.getOrDefault(JSONObject()))
        } catch (e: Exception) {
            Antwort(0, JSONObject().put("fehler", e.javaClass.simpleName))
        }
    }

    /** Anfrage direkt an den PC im Heimnetz (alle bekannten Adressen nacheinander). */
    fun direkt(pc: Pc, methode: String, pfad: String, daten: JSONObject?, zeit: Int = 1500): Pair<Antwort, String?> {
        val roh = daten?.toString()?.toByteArray() ?: ByteArray(0)
        var letzte = Antwort(0, JSONObject())
        for (a in pc.adressen) {
            val k = koepfe(pc.id, pc.geheimnis, methode, pfad, roh)
            val r = anfrage("http://$a:${pc.port}$pfad", methode, if (methode == "POST") roh else null, k, zeit)
            if (r.status != 0) return Pair(r, a)
            letzte = r
        }
        return Pair(letzte, null)
    }

    /** Anfrage an den Server (signiert mit dem Server-Schlüssel). */
    fun server(s: Server, pfad: String, daten: JSONObject, zeit: Int = 5000): Antwort {
        val roh = daten.toString().toByteArray()
        val voll = URL(s.url).path.trimEnd('/') + pfad      // z. B. /gibeon-remote/wecken
        return anfrage(s.url.trimEnd('/') + pfad, "POST", roh, koepfe(s.id, s.geheimnis, "POST", voll, roh), zeit)
    }

    /** Über den Server an den PC weiterreichen – der PC prüft seine eigene Signatur. */
    fun ueberServer(s: Server, pc: Pc, adresse: String, methode: String, pfad: String, daten: JSONObject?): Antwort {
        val roh = daten?.toString()?.toByteArray() ?: ByteArray(0)
        val k = koepfe(pc.id, pc.geheimnis, methode, pfad, roh)
        val auftrag = JSONObject().put("adresse", adresse).put("port", pc.port).put("methode", methode).put("pfad", pfad)
            .put("koepfe", JSONObject(k)).put("inhalt", Base64.encodeToString(roh, Base64.NO_WRAP))
        val r = server(s, "/weiter", auftrag, 8000)
        if (!r.ok) return r
        return Antwort(r.daten.optInt("status", 0), r.daten.optJSONObject("inhalt") ?: JSONObject())
    }

    /** Magic Packet ins WLAN (Heimnetz). Gibt die Zahl der gesendeten Pakete zurück. */
    fun wecken(pc: Pc): Int {
        val hex = pc.mac.replace(":", "").replace("-", "")
        if (hex.length != 12) return 0
        val mac = ByteArray(6) { hex.substring(it * 2, it * 2 + 2).toInt(16).toByte() }
        val paket = ByteArray(6 + 16 * 6)
        for (i in 0 until 6) paket[i] = 0xff.toByte()
        for (i in 0 until 16) System.arraycopy(mac, 0, paket, 6 + i * 6, 6)
        val ziele = linkedSetOf("255.255.255.255")
        pc.adressen.forEach { a -> a.split(".").takeIf { it.size == 4 }?.let { ziele.add("${it[0]}.${it[1]}.${it[2]}.255") } }
        var n = 0
        try {
            DatagramSocket().use { s ->
                s.broadcast = true
                for (z in ziele) for (port in intArrayOf(9, 7)) {
                    try {
                        s.send(DatagramPacket(paket, paket.size, InetAddress.getByName(z), port)); n++
                    } catch (_: Exception) {
                    }
                }
            }
        } catch (_: Exception) {
        }
        return n
    }
}
