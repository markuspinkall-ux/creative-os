package de.gibeonos.remote

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/** Neue Fassung der App von der Gibeon-OS-Webseite holen und von Android installieren lassen. */
data class NeueFassung(val code: Long, val name: String, val apk: String, val groesse: Long)

object Aktualisierung {
    const val QUELLE = "https://markuspinkall-ux.github.io/creative-os/download/version.json"
    private const val NUR_VON = "https://markuspinkall-ux.github.io/creative-os/"

    fun eigeneFassung(ctx: Context): Long {
        val info = ctx.packageManager.getPackageInfo(ctx.packageName, 0)
        return if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else @Suppress("DEPRECATION") info.versionCode.toLong()
    }

    fun eigenerName(ctx: Context): String = ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName ?: "?"

    /** null = nichts Neues (oder keine Verbindung). Läuft im Hintergrund-Thread. */
    fun pruefe(ctx: Context): NeueFassung? {
        val c = URL(QUELLE).openConnection() as HttpURLConnection
        c.connectTimeout = 8000; c.readTimeout = 8000; c.useCaches = false
        try {
            if (c.responseCode != 200) return null
            val j = JSONObject(c.inputStream.bufferedReader().readText())
            val neu = NeueFassung(j.optLong("versionCode"), j.optString("versionName"), j.optString("apk"), j.optLong("groesse"))
            // nur von unserer eigenen Webseite installieren
            if (!neu.apk.startsWith(NUR_VON) || neu.code <= eigeneFassung(ctx)) return null
            return neu
        } finally { c.disconnect() }
    }

    /** APK in den Cache laden; fortschritt bekommt 0..100. Läuft im Hintergrund-Thread. */
    fun lade(ctx: Context, neu: NeueFassung, fortschritt: (Int) -> Unit): File {
        val ordner = File(ctx.cacheDir, "updates").apply { mkdirs() }
        ordner.listFiles()?.forEach { it.delete() }
        val ziel = File(ordner, "GibeonRemote-${neu.code}.apk")
        val c = URL(neu.apk).openConnection() as HttpURLConnection
        c.connectTimeout = 10000; c.readTimeout = 20000
        try {
            if (c.responseCode != 200) throw java.io.IOException("HTTP ${c.responseCode}")
            val gesamt = if (c.contentLengthLong > 0) c.contentLengthLong else neu.groesse
            var gelesen = 0L
            c.inputStream.use { ein ->
                ziel.outputStream().use { aus ->
                    val puffer = ByteArray(32 * 1024)
                    while (true) {
                        val n = ein.read(puffer); if (n < 0) break
                        aus.write(puffer, 0, n); gelesen += n
                        if (gesamt > 0) fortschritt((gelesen * 100 / gesamt).toInt().coerceIn(0, 100))
                    }
                }
            }
            if (neu.groesse > 0 && gelesen != neu.groesse) throw java.io.IOException("unvollständig")
            return ziel
        } finally { c.disconnect() }
    }

    /** true = Android-Installation geöffnet; false = erst „Unbekannte Apps installieren“ erlauben. */
    fun installiere(a: Activity, datei: File): Boolean {
        if (Build.VERSION.SDK_INT >= 26 && !a.packageManager.canRequestPackageInstalls()) {
            a.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${a.packageName}")))
            return false
        }
        val uri = FileProvider.getUriForFile(a, "${a.packageName}.dateien", datei)
        a.startActivity(Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        })
        return true
    }
}
