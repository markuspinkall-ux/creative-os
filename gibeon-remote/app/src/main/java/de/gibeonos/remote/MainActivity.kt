package de.gibeonos.remote

import android.app.AlertDialog
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.TextUtils
import android.view.Gravity
import android.view.TextureView
import android.view.View
import android.view.ViewOutlineProvider
import android.view.WindowManager
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.result.contract.ActivityResultContracts
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale
import java.util.concurrent.Executors

class MainActivity : FragmentActivity() {
    private val TEXT = 0xff1b1f3a.toInt()
    private val LEISE = 0xff5a5f78.toInt()
    private val AKZENT = 0xff4f5be3.toInt()
    private val GLAS = 0xc7ffffff.toInt()
    private val GLAS_RAND = 0xf2ffffff.toInt()
    private val KACHEL = 0xe6eef0f8.toInt()

    private lateinit var speicher: Speicher
    private val haupt = Handler(Looper.getMainLooper())
    private val arbeit = Executors.newSingleThreadExecutor()
    private var demo: String? = null

    // Zustand
    private var an: Boolean? = null
    private var weg = "suche"            // heim | server | keiner | suche
    private var stand = JSONObject()
    private var serverAdresse: String? = null
    private var weckenBis = 0L
    private var ausBis = 0L
    private var pruefLaeuft = false
    private var sichtbar = false

    // Ansicht
    private lateinit var wurzel: FrameLayout
    private lateinit var inhalt: LinearLayout
    private lateinit var wegChip: TextView
    private lateinit var kicker: TextView
    private lateinit var titel: TextView
    private lateinit var untertitel: TextView
    private lateinit var schieber: SchiebeKnopf
    private lateinit var werte: List<TextView>
    private var koppelnZeigen = false
    private var entsperrKnopf: View? = null
    private var updateChip: TextView? = null
    private var neueFassung: NeueFassung? = null
    private var updateGeprueft = 0L

    // Bereich „Kamera“ (Handy als Kamera für Gibeon Studio)
    private var bereich = "pc"                 // pc | kamera
    private var sender: KameraSender? = null
    private var kameraVorne = false
    private var kameraBreite = 1920
    private var kameraZustand: TextView? = null
    private var kameraKnopf: TextView? = null
    private var kameraLive = false
    private val kameraErlaubnis = registerForActivityResult(ActivityResultContracts.RequestPermission()) { ok ->
        if (ok) kameraStarten() else Toast.makeText(this, R.string.kamera_erlauben, Toast.LENGTH_LONG).show()
    }

    private val scanner = registerForActivityResult(ScanContract()) { r -> r.contents?.let { gescannt(it) } }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        speicher = Speicher(this)
        demo = intent.getStringExtra("demo")
        WindowCompat.setDecorFitsSystemWindows(window, false)
        wurzel = FrameLayout(this)
        wurzel.addView(ImageView(this).apply {
            setImageResource(R.drawable.jupiter); scaleType = ImageView.ScaleType.CENTER_CROP
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, FrameLayout.LayoutParams(-1, -1))
        inhalt = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        wurzel.addView(inhalt, FrameLayout.LayoutParams(-1, -1))
        ViewCompat.setOnApplyWindowInsetsListener(wurzel) { _, ins ->
            val b = ins.getInsets(WindowInsetsCompat.Type.systemBars())
            inhalt.setPadding(dp(20), b.top + dp(14), dp(20), b.bottom + dp(20))
            ins
        }
        setContentView(wurzel)
        if (demo != null) zeigeDemo() else zeige()
    }

    override fun onNewIntent(intent: android.content.Intent) {
        super.onNewIntent(intent)
        demo = intent.getStringExtra("demo")
        if (demo != null) zeigeDemo()
    }

    override fun onResume() {
        super.onResume()
        sichtbar = true
        if (demo == null) { takt(); updateSuchen(still = true) }
    }

    override fun onPause() {
        super.onPause()
        sichtbar = false
        if (sender?.aktiv == true) kameraStoppen()        // im Hintergrund darf Android die Kamera nicht weitergeben
    }

    private fun takt() {
        if (!sichtbar || demo != null) return
        if (bereich == "pc") pruefen()
        haupt.postDelayed({ takt() }, 3000)
    }

    // ---------------------------------------------------------------- Bausteine

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun flaeche(farbe: Int, radius: Int, rand: Int? = null) = GradientDrawable().apply {
        setColor(farbe); cornerRadius = dp(radius).toFloat()
        if (rand != null) setStroke(dp(1), rand)
    }

    private fun klickbar(v: View, farbe: Int, radius: Int, rand: Int?) {
        v.background = RippleDrawable(ColorStateList.valueOf(0x224f5be3), flaeche(farbe, radius, rand), null)
        v.isClickable = true; v.isFocusable = true
    }

    private fun text(t: String, groesse: Float, farbe: Int = TEXT, fett: Boolean = false) = TextView(this).apply {
        text = t; textSize = groesse; setTextColor(farbe)
        typeface = Typeface.create("sans-serif", if (fett) Typeface.BOLD else Typeface.NORMAL)
        includeFontPadding = false
    }

    private fun chip(t: String, symbol: Int? = null) = text(t, 13f, TEXT, true).apply {
        setPadding(dp(14), dp(9), dp(14), dp(9))
        background = flaeche(0xb3ffffff.toInt(), 99, GLAS_RAND)
        gravity = Gravity.CENTER_VERTICAL
        if (symbol != null) {
            val bild = getDrawable(symbol)?.mutate()?.apply { setBounds(0, 0, dp(16), dp(16)) }
            setCompoundDrawablesRelative(bild, null, null, null)
            compoundDrawablePadding = dp(6)
        }
    }

    private fun knopf(symbol: Int, name: String, beiKlick: () -> Unit) = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER
        klickbar(this, 0xb8ffffff.toInt(), 22, GLAS_RAND)
        addView(ImageView(this@MainActivity).apply { setImageResource(symbol) }, LinearLayout.LayoutParams(dp(22), dp(22)))
        // Beschriftung genau unter dem Symbol (sonst wäre das Textfeld so breit wie der Knopf und linksbündig)
        addView(text(name, 12f, TEXT, true).apply { setPadding(0, dp(6), 0, 0); gravity = Gravity.CENTER; maxLines = 1 },
            LinearLayout.LayoutParams(-2, -2))
        contentDescription = name
        setOnClickListener { beiKlick() }
    }

    private fun lp(w: Int, h: Int, gewicht: Float = 0f, oben: Int = 0) =
        LinearLayout.LayoutParams(w, h, gewicht).apply { topMargin = oben }

    // ---------------------------------------------------------------- Hauptansicht

    private fun zeige() {
        val pc = speicher.pc()
        if (bereich == "kamera") zeigeKamera()
        else if (pc == null || koppelnZeigen) zeigeKoppeln(pc != null) else zeigeHaupt(pc)
        leisteUnten()
    }

    /** Untere Leiste: „PC“ und „Kamera“ – im Glas-Design wie der Rest. */
    private fun leisteUnten() {
        val leiste = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL; background = flaeche(GLAS, 26, GLAS_RAND)
            elevation = dp(4).toFloat(); setPadding(dp(6), dp(6), dp(6), dp(6))
        }
        listOf(Triple("pc", R.drawable.ic_pc, R.string.tab_pc), Triple("kamera", R.drawable.ic_kamera, R.string.tab_kamera)).forEach { (id, symbol, name) ->
            val an = bereich == id
            // Symbol und Wort zusammen mittig (nicht das Symbol am Rand)
            val t = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER
                background = if (an) flaeche(0xffeceef8.toInt(), 20) else null
                isClickable = true; isFocusable = true; contentDescription = getString(name)
                addView(ImageView(this@MainActivity).apply {
                    setImageResource(symbol); if (!an) imageTintList = ColorStateList.valueOf(LEISE)
                }, LinearLayout.LayoutParams(dp(20), dp(20)).apply { marginEnd = dp(8) })
                addView(text(getString(name), 14f, if (an) AKZENT else LEISE, true))
                setOnClickListener {
                    if (bereich == id) return@setOnClickListener
                    if (bereich == "kamera" && sender?.aktiv == true) kameraStoppen()
                    bereich = id; zeige(); if (id == "pc") pruefen()
                }
            }
            leiste.addView(t, LinearLayout.LayoutParams(0, dp(48), 1f))
        }
        inhalt.addView(leiste, lp(-1, -2, 0f, dp(14)))
    }

    // ---------------------------------------------------------------- Kamera für Studio

    private fun zeigeKamera() {
        inhalt.removeAllViews()
        kameraZustand = null; kameraKnopf = null
        val kopf = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        kopf.addView(chip(getString(R.string.app_name)))
        kopf.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        val link = speicher.studio?.let { StudioLink.aus(it) }
        if (link != null) {
            kameraZustand = chip(getString(if (kameraLive) R.string.kamera_gekoppelt else R.string.kamera_bereit), R.drawable.ic_kamera)
            kopf.addView(kameraZustand)
        }
        inhalt.addView(kopf)
        if (link == null && demo == null) { kameraKoppeln(); return }

        // Bild: so wie es nach Studio geht, bildfüllend in einer runden Glaskarte
        val bild = FrameLayout(this).apply {
            background = flaeche(0xff232836.toInt(), 30); clipToOutline = true; outlineProvider = ViewOutlineProvider.BACKGROUND
            elevation = dp(6).toFloat()
        }
        if (demo != null) {
            bild.addView(ImageView(this).apply { setImageResource(R.drawable.jupiter); scaleType = ImageView.ScaleType.CENTER_CROP }, FrameLayout.LayoutParams(-1, -1))
        } else {
            val tv = TextureView(this)
            bild.addView(tv, FrameLayout.LayoutParams(-1, -1))
            tv.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> sender?.anpassen() }
            sender?.stoppe()
            sender = KameraSender(this, tv) { z, bps -> kameraMeldung(z, bps) }
        }
        val live = text(if (demo != null) getString(R.string.kamera_live, 30) else getString(R.string.kamera_bereit), 12f, Color.WHITE, true).apply {
            background = flaeche(0x99232836.toInt(), 99); setPadding(dp(12), dp(7), dp(12), dp(7))
        }
        bild.addView(live, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.START).apply { setMargins(dp(14), dp(14), 0, 0) })
        kameraZustandText = live
        inhalt.addView(bild, lp(-1, 0, 1f, dp(14)))

        inhalt.addView(text(getString(R.string.kamera_hinweis), 12f, LEISE).apply { gravity = Gravity.CENTER; setPadding(dp(8), 0, dp(8), 0) }, lp(-1, -2, 0f, dp(10)))

        val reihe = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        val knoepfe = listOf(
            knopf(R.drawable.ic_wechseln, getString(R.string.kamera_wechseln)) { kameraVorne = !kameraVorne; if (sender?.aktiv == true) kameraStarten() },
            knopf(R.drawable.ic_hd, if (kameraBreite >= 1920) "1080p" else "720p") {
                kameraBreite = if (kameraBreite >= 1920) 1280 else 1920; val lief = sender?.aktiv == true; zeige(); if (lief) kameraStarten()
            },
            knopf(R.drawable.ic_qr, getString(R.string.kamera_neu)) { scannen() },
        )
        knoepfe.forEachIndexed { i, k -> reihe.addView(k, LinearLayout.LayoutParams(0, dp(74), 1f).apply { if (i > 0) marginStart = dp(10) }) }
        inhalt.addView(reihe, lp(-1, -2, 0f, dp(12)))

        kameraKnopf = text(getString(if (kameraLive || demo != null) R.string.kamera_stoppen else R.string.kamera_starten), 16f, Color.WHITE, true).apply {
            gravity = Gravity.CENTER
            background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
                if (kameraLive || demo != null) intArrayOf(0xff5ec9a6.toInt(), AKZENT) else intArrayOf(0xff5b67f0.toInt(), 0xff8b5cf6.toInt()))
                .apply { cornerRadius = dp(20).toFloat() }
            elevation = dp(4).toFloat()
            isClickable = true; isFocusable = true
            setOnClickListener { if (sender?.aktiv == true) kameraStoppen() else kameraStarten() }
        }
        inhalt.addView(kameraKnopf, lp(-1, dp(58), 0f, dp(12)))
    }

    private var kameraZustandText: TextView? = null

    private fun kameraKoppeln() {
        val dunkel = FrameLayout(this).apply { background = flaeche(0xff232836.toInt(), 28) }
        val symbol = ImageView(this).apply { setImageResource(R.drawable.ic_kamera); imageTintList = ColorStateList.valueOf(0xff8fb3ff.toInt()) }
        dunkel.addView(symbol, FrameLayout.LayoutParams(dp(84), dp(84), Gravity.CENTER).apply { bottomMargin = dp(40) })
        val scan = text(getString(R.string.kamera_scannen), 16f, Color.WHITE, true).apply {
            gravity = Gravity.CENTER
            background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(0xff5b67f0.toInt(), 0xff8b5cf6.toInt())).apply { cornerRadius = dp(18).toFloat() }
            isClickable = true; isFocusable = true
            setOnClickListener { scannen() }
        }
        dunkel.addView(scan, FrameLayout.LayoutParams(-1, dp(54), Gravity.BOTTOM).apply { setMargins(dp(18), 0, dp(18), dp(18)) })
        inhalt.addView(text(getString(R.string.kamera_titel), 24f, TEXT, true), lp(-1, -2, 0f, dp(16)))
        inhalt.addView(text(getString(R.string.kamera_koppeln_text), 14f, LEISE), lp(-1, -2, 0f, dp(6)))
        inhalt.addView(dunkel, lp(-1, dp(240), 0f, dp(16)))
        val schritte = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; background = flaeche(GLAS, 24, GLAS_RAND); setPadding(dp(18), dp(18), dp(18), dp(18))
        }
        listOf(R.string.kamera_schritt1, R.string.kamera_schritt2, R.string.kamera_schritt3).forEachIndexed { i, st ->
            val z = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            z.addView(text("${i + 1}", 13f, AKZENT, true).apply { gravity = Gravity.CENTER; background = flaeche(0xffeceef8.toInt(), 99) },
                LinearLayout.LayoutParams(dp(28), dp(28)).apply { marginEnd = dp(12) })
            z.addView(text(getString(st), 14f, 0xff3a3f5a.toInt()).apply { includeFontPadding = true }, LinearLayout.LayoutParams(0, -2, 1f))
            schritte.addView(z, lp(-1, -2, 0f, if (i > 0) dp(14) else 0))
        }
        inhalt.addView(schritte, lp(-1, -2, 0f, dp(16)))
        inhalt.addView(View(this), lp(-1, 0, 1f))
    }

    private fun kameraStarten() {
        if (demo != null) return
        val link = speicher.studio?.let { StudioLink.aus(it) } ?: return
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            kameraErlaubnis.launch(Manifest.permission.CAMERA); return
        }
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        sender?.starte(link, kameraVorne, kameraBreite)
        kameraLive = true
        kameraKnopfAnzeigen()
    }

    private fun kameraStoppen() {
        sender?.stoppe()
        kameraLive = false
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        kameraZustandText?.text = getString(R.string.kamera_bereit)
        kameraZustand?.text = getString(R.string.kamera_bereit)
        kameraKnopfAnzeigen()
    }

    private fun kameraKnopfAnzeigen() {
        val k = kameraKnopf ?: return
        k.text = getString(if (kameraLive) R.string.kamera_stoppen else R.string.kamera_starten)
        k.background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
            if (kameraLive) intArrayOf(0xff5ec9a6.toInt(), AKZENT) else intArrayOf(0xff5b67f0.toInt(), 0xff8b5cf6.toInt()))
            .apply { cornerRadius = dp(20).toFloat() }
    }

    private fun kameraMeldung(zustand: String, bps: Int) {
        val t = when (zustand) {
            "live" -> getString(R.string.kamera_live, bps)
            "verbindet" -> getString(R.string.kamera_verbindet)
            "getrennt" -> getString(R.string.kamera_getrennt)
            "abgelaufen" -> getString(R.string.kamera_abgelaufen)
            "kodierer" -> getString(R.string.kamera_kodierer)
            else -> getString(R.string.kamera_keine)
        }
        kameraZustandText?.text = t
        kameraZustand?.text = getString(if (zustand == "live") R.string.kamera_gekoppelt else R.string.kamera_bereit)
        if (zustand in listOf("abgelaufen", "kodierer", "keine_kamera")) {
            Toast.makeText(this, t, Toast.LENGTH_LONG).show(); kameraStoppen()
        }
    }

    private fun zeigeHaupt(pc: Pc) {
        inhalt.removeAllViews()
        val kopf = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        kopf.addView(chip(getString(R.string.app_name)))
        kopf.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        updateChip = chip(getString(R.string.update_da), R.drawable.ic_update).apply {
            setTextColor(AKZENT); visibility = if (neueFassung != null) View.VISIBLE else View.GONE
            setOnClickListener { updateFragen() }
        }
        kopf.addView(updateChip, LinearLayout.LayoutParams(-2, -2).apply { marginEnd = dp(8) })
        wegChip = chip(getString(R.string.suche), R.drawable.ic_wlan)
        kopf.addView(wegChip)
        inhalt.addView(kopf)
        inhalt.addView(View(this), lp(-1, 0, 1f))

        val karte = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = flaeche(GLAS, 30, GLAS_RAND)
            elevation = dp(6).toFloat()
            setPadding(dp(22), dp(22), dp(22), dp(22))
        }
        kicker = text(pc.name.uppercase(Locale.getDefault()), 13f, AKZENT, true).apply { letterSpacing = 0.08f }
        titel = text("", 28f, TEXT, true).apply { setPadding(0, dp(6), 0, 0) }
        untertitel = text("", 14f, LEISE).apply { setPadding(0, dp(6), 0, 0) }
        karte.addView(kicker); karte.addView(titel); karte.addView(untertitel)
        schieber = SchiebeKnopf(this).apply { beiFertig = { geschoben() } }
        karte.addView(schieber, lp(-1, -2, 0f, dp(18)))
        val zeile = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        val namen = listOf(R.string.grafikkarte, R.string.prozessor, R.string.speicher)
        werte = namen.mapIndexed { i, n ->
            val k = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL; background = flaeche(KACHEL, 18); setPadding(dp(12), dp(12), dp(12), dp(12))
            }
            k.addView(text(getString(n), 11f, LEISE))
            val w = text("–", 16f, TEXT, true).apply { setPadding(0, dp(4), 0, 0); maxLines = 1; ellipsize = TextUtils.TruncateAt.END }
            k.addView(w)
            zeile.addView(k, LinearLayout.LayoutParams(0, -2, 1f).apply { if (i > 0) marginStart = dp(10) })
            w
        }
        karte.addView(zeile, lp(-1, -2, 0f, dp(18)))
        inhalt.addView(karte, lp(-1, -2))

        val leiste = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        val knoepfe = listOf(
            knopf(R.drawable.ic_neustart, getString(R.string.neustart)) { aktion("neustart") },
            knopf(R.drawable.ic_schlafen, getString(R.string.schlafen)) { aktion("schlafen") },
            knopf(R.drawable.ic_sperren, getString(R.string.sperren)) { aktion("sperren") },
            knopf(R.drawable.ic_mehr, getString(R.string.mehr)) { mehr() },
        )
        knoepfe.forEachIndexed { i, k -> leiste.addView(k, LinearLayout.LayoutParams(0, dp(78), 1f).apply { if (i > 0) marginStart = dp(10) }) }
        inhalt.addView(leiste, lp(-1, -2, 0f, dp(14)))
        // Entsperren mit Gesicht/Fingerabdruck – nur sichtbar, wenn der PC es erlaubt und das Handy im Heimnetz ist
        entsperrKnopf = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER
            klickbar(this, 0xb8ffffff.toInt(), 22, GLAS_RAND)
            addView(ImageView(this@MainActivity).apply { setImageResource(R.drawable.ic_gesicht) }, LinearLayout.LayoutParams(dp(22), dp(22)))
            addView(text(getString(R.string.entsperren), 14f, TEXT, true).apply { setPadding(dp(10), 0, 0, 0) })
            contentDescription = getString(R.string.entsperren)
            setOnClickListener { entsperren() }
            visibility = View.GONE
        }
        inhalt.addView(entsperrKnopf, lp(-1, dp(58), 0f, dp(10)))
        aktualisiere()
    }

    private fun dauer(sek: Int): String {
        val m = sek / 60
        return when {
            m < 60 -> getString(R.string.min, m)
            m < 60 * 48 -> getString(R.string.std, m / 60, m % 60)
            else -> getString(R.string.tage, m / 1440)
        }
    }

    private fun aktualisiere() {
        if (!::titel.isInitialized || speicher.pc() == null || bereich != "pc") return
        val jetzt = System.currentTimeMillis()
        val bild = getDrawable(if (weg == "server") R.drawable.ic_server else R.drawable.ic_wlan)?.mutate()?.apply { setBounds(0, 0, dp(16), dp(16)) }
        wegChip.setCompoundDrawablesRelative(bild, null, null, null)
        wegChip.text = getString(when (weg) {
            "heim" -> R.string.heimnetz; "server" -> R.string.unterwegs; "keiner" -> R.string.nicht_erreichbar; else -> R.string.suche
        })
        val wird = weckenBis > jetzt && an != true
        val runter = ausBis > jetzt && an == true
        titel.text = getString(when {
            runter -> R.string.faehrt_herunter; wird -> R.string.wird_geweckt; an == true -> R.string.laeuft; else -> R.string.aus
        })
        untertitel.text = when {
            wird -> getString(R.string.wecken_text)
            an == true && stand.has("laufzeit") -> getString(R.string.seit, dauer(stand.optInt("laufzeit")))
            an == true -> ""
            else -> speicher.zuletzt(speicher.pc()!!.id).takeIf { it > 0 }?.let {
                getString(R.string.zuletzt_gesehen, android.text.format.DateUtils.getRelativeTimeSpanString(it).toString())
            } ?: getString(R.string.aus_text)
        }
        schieber.text = getString(if (an == true) R.string.zum_ausschalten else R.string.zum_einschalten)
        schieber.farben = if (an == true) intArrayOf(0xff5ec9a6.toInt(), AKZENT) else intArrayOf(0xff5b67f0.toInt(), 0xff8b5cf6.toInt())
        schieber.isEnabled = !wird && !runter
        schieber.alpha = if (schieber.isEnabled) 1f else 0.6f
        if (an == true) {
            val gpu = stand.opt("gpu_temp"); val cpu = stand.opt("cpu")
            val ram = stand.optLong("ram_belegt", -1)
            werte[0].text = if (gpu is Number) "${gpu.toInt()} °C" else "–"
            werte[1].text = if (cpu is Number) "${cpu.toInt()} %" else "–"
            werte[2].text = if (ram >= 0) String.format(Locale.getDefault(), "%.1f GB", ram / 1e9) else "–"
        } else werte.forEach { it.text = "–" }
        val darf = stand.optJSONArray("aktionen")?.let { a -> (0 until a.length()).any { a.optString(it) == "entsperren" } } ?: false
        entsperrKnopf?.visibility = if (an == true && weg == "heim" && darf) View.VISIBLE else View.GONE
        updateChip?.visibility = if (neueFassung != null) View.VISIBLE else View.GONE
    }

    // ---------------------------------------------------------------- Entsperren

    private fun entsperren() {
        val erlaubt = BiometricManager.Authenticators.BIOMETRIC_WEAK or BiometricManager.Authenticators.DEVICE_CREDENTIAL
        if (BiometricManager.from(this).canAuthenticate(erlaubt) != BiometricManager.BIOMETRIC_SUCCESS) {
            Toast.makeText(this, R.string.keine_sperre, Toast.LENGTH_LONG).show(); return
        }
        val pc = speicher.pc() ?: return
        val info = BiometricPrompt.PromptInfo.Builder()
            .setTitle(getString(R.string.entsperren_titel, pc.name))
            .setSubtitle(getString(R.string.entsperren_text))
            .setAllowedAuthenticators(erlaubt)
            .build()
        BiometricPrompt(this, ContextCompat.getMainExecutor(this), object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) { entsperrenSenden() }
            override fun onAuthenticationError(code: Int, meldung: CharSequence) {
                if (code != BiometricPrompt.ERROR_USER_CANCELED && code != BiometricPrompt.ERROR_NEGATIVE_BUTTON && code != BiometricPrompt.ERROR_CANCELED)
                    Toast.makeText(this@MainActivity, meldung, Toast.LENGTH_SHORT).show()
            }
        }).authenticate(info)
    }

    /** Nur direkt im Heimnetz – nie über den Server. */
    private fun entsperrenSenden() {
        val pc = speicher.pc() ?: return
        if (!imWlan()) { Toast.makeText(this, R.string.entsperren_nur_heim, Toast.LENGTH_LONG).show(); return }
        val daten = JSONObject().put("was", "entsperren").put("handy", Build.MODEL)
        arbeit.execute {
            val r = Netz.direkt(pc, "POST", "/aktion", daten).first
            haupt.post {
                if (r.ok) Toast.makeText(this, R.string.entsperrt, Toast.LENGTH_SHORT).show()
                else Toast.makeText(this, getString(R.string.befehl_fehler,
                    r.daten.optString("fehler").ifEmpty { getString(R.string.entsperren_nur_heim) }), Toast.LENGTH_LONG).show()
            }
        }
    }

    // ---------------------------------------------------------------- Update

    private fun updateSuchen(still: Boolean) {
        val jetzt = System.currentTimeMillis()
        if (still && jetzt - updateGeprueft < 6 * 3600_000L) return
        updateGeprueft = jetzt
        arbeit.execute {
            val neu = try { Aktualisierung.pruefe(this) } catch (e: Exception) { null }
            haupt.post {
                neueFassung = neu
                aktualisiere()
                if (!still) {
                    if (neu != null) updateFragen()
                    else Toast.makeText(this, getString(R.string.update_keins, Aktualisierung.eigenerName(this)), Toast.LENGTH_SHORT).show()
                }
            }
        }
    }

    private fun updateFragen() {
        val neu = neueFassung ?: return
        AlertDialog.Builder(this).setTitle(R.string.update_da)
            .setMessage(getString(R.string.update_frage, Aktualisierung.eigenerName(this), neu.name))
            .setPositiveButton(R.string.update_installieren) { _, _ -> updateLaden(neu) }
            .setNegativeButton(R.string.abbrechen, null).show()
    }

    private fun updateLaden(neu: NeueFassung) {
        updateChip?.text = getString(R.string.update_laedt, 0)
        arbeit.execute {
            val datei = try {
                Aktualisierung.lade(this, neu) { p -> haupt.post { updateChip?.text = getString(R.string.update_laedt, p) } }
            } catch (e: Exception) { null }
            haupt.post {
                updateChip?.text = getString(R.string.update_da)
                if (datei == null) Toast.makeText(this, R.string.update_fehler, Toast.LENGTH_LONG).show()
                else if (!Aktualisierung.installiere(this, datei)) Toast.makeText(this, R.string.update_erlauben, Toast.LENGTH_LONG).show()
            }
        }
    }

    // ---------------------------------------------------------------- Netz

    private fun imWlan(): Boolean {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val caps = cm.getNetworkCapabilities(cm.activeNetwork) ?: return false
        return caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) || caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)
    }

    private fun pruefen() {
        val pc = speicher.pc() ?: return
        if (pruefLaeuft) return
        pruefLaeuft = true
        val server = speicher.server
        val wlan = imWlan()
        arbeit.execute {
            var neuAn: Boolean? = false
            var neuWeg = if (wlan) "heim" else "keiner"
            var daten = JSONObject()
            var adresse: String? = null
            val (r, _) = if (wlan) Netz.direkt(pc, "GET", "/status", null) else Pair(Antwort(0, JSONObject()), null)
            if (r.ok) {
                neuAn = true; neuWeg = "heim"; daten = r.daten
            } else if (server != null) {
                val s = Netz.server(server, "/status", JSONObject().put("adressen", JSONArray(pc.adressen)).put("port", pc.port))
                if (s.ok) {
                    neuWeg = if (wlan && r.status != 0) "heim" else "server"
                    if (s.daten.optBoolean("an")) {
                        adresse = s.daten.optString("adresse")
                        val st = Netz.ueberServer(server, pc, adresse, "GET", "/status", null)
                        neuAn = true
                        if (st.ok) daten = st.daten
                    }
                } else if (!wlan) neuWeg = "keiner"
            }
            haupt.post {
                pruefLaeuft = false
                val vorher = an
                an = neuAn; weg = neuWeg; stand = daten; serverAdresse = adresse
                if (an == true) {
                    speicher.merkeZuletzt(pc.id); weckenBis = 0
                    // neuer Name am PC (z. B. „Gibeon OS“ statt des alten Rechnernamens) – übernehmen
                    val neuName = daten.optString("name")
                    if (neuName.isNotEmpty() && neuName != pc.name) {
                        speicher.speichere(pc.copy(name = neuName))
                        if (::kicker.isInitialized) kicker.text = neuName.uppercase(Locale.getDefault())
                    }
                }
                if (an != true) ausBis = 0
                if (weckenBis in 1 until System.currentTimeMillis() && an != true) {
                    weckenBis = 0
                    Toast.makeText(this, R.string.nicht_aufgewacht, Toast.LENGTH_LONG).show()
                }
                aktualisiere()
                if (vorher != null && vorher != an && ::titel.isInitialized && !koppelnZeigen) titel.announceForAccessibility(titel.text)
            }
        }
    }

    private fun geschoben() {
        if (demo != null) { an = !(an ?: false); aktualisiere(); return }
        if (an == true) aktion("herunterfahren") else wecken()
    }

    private fun wecken() {
        val pc = speicher.pc() ?: return
        val server = speicher.server
        weckenBis = System.currentTimeMillis() + 120_000
        aktualisiere()
        arbeit.execute {
            val direkt = if (imWlan()) Netz.wecken(pc) else 0
            val ueber = server?.let { Netz.server(it, "/wecken", JSONObject().put("mac", pc.mac)).ok } ?: false
            haupt.post {
                if (direkt == 0 && !ueber) {
                    weckenBis = 0; aktualisiere()
                    Toast.makeText(this, R.string.weckt_nicht, Toast.LENGTH_LONG).show()
                } else Toast.makeText(this, R.string.weckt, Toast.LENGTH_SHORT).show()
            }
        }
    }

    private fun aktionsName(was: String) = getString(when (was) {
        "neustart" -> R.string.neustart; "schlafen" -> R.string.schlafen; "sperren" -> R.string.sperren
        "leiser" -> R.string.leiser; "lauter" -> R.string.lauter; "stumm" -> R.string.stumm; else -> R.string.zum_ausschalten
    })

    private fun aktion(was: String) {
        if (demo != null) return
        val pc = speicher.pc() ?: return
        val server = speicher.server
        val adresse = serverAdresse ?: pc.adressen.firstOrNull()
        val daten = JSONObject().put("was", was).put("handy", Build.MODEL)
        arbeit.execute {
            var r = if (weg != "server" && imWlan()) Netz.direkt(pc, "POST", "/aktion", daten).first else Antwort(0, JSONObject())
            if (r.status == 0 && server != null && adresse != null) r = Netz.ueberServer(server, pc, adresse, "POST", "/aktion", daten)
            haupt.post {
                if (r.ok) {
                    if (was == "herunterfahren") ausBis = System.currentTimeMillis() + 60_000
                    Toast.makeText(this, getString(R.string.befehl_gesendet, aktionsName(was)), Toast.LENGTH_SHORT).show()
                } else {
                    val grund = r.daten.optString("fehler").ifEmpty { getString(R.string.nicht_erreichbar) }
                    Toast.makeText(this, getString(R.string.befehl_fehler, grund), Toast.LENGTH_LONG).show()
                }
                aktualisiere()
            }
        }
    }

    private fun mehr() {
        val pc = speicher.pc() ?: return
        val punkte = mutableListOf<Pair<String, () -> Unit>>(
            getString(R.string.leiser) to { aktion("leiser") },
            getString(R.string.lauter) to { aktion("lauter") },
            getString(R.string.stumm) to { aktion("stumm") },
        )
        val andere = speicher.pcs.filter { it.id != pc.id }
        andere.forEach { o -> punkte.add("${getString(R.string.pc_wechseln)}: ${o.name}" to { speicher.aktiv = o.id; an = null; weg = "suche"; zeige(); pruefen() }) }
        punkte.add(getString(R.string.pc_weiterer) to { koppelnZeigen = true; zeige() })
        if (speicher.server == null) punkte.add(getString(R.string.server_koppeln) to { scannen() })
        else punkte.add(getString(R.string.server_entfernen) to { speicher.server = null; aktualisiere() })
        punkte.add(getString(R.string.update_suchen) to { updateSuchen(still = false) })
        punkte.add(getString(R.string.pc_entfernen) to {
            AlertDialog.Builder(this).setMessage(getString(R.string.entfernen_frage, pc.name))
                .setPositiveButton(R.string.entfernen) { _, _ -> speicher.entferne(pc.id); an = null; zeige() }
                .setNegativeButton(R.string.abbrechen, null).show()
        })
        AlertDialog.Builder(this).setTitle(pc.name)
            .setItems(punkte.map { it.first }.toTypedArray()) { _, i -> punkte[i].second() }
            .setNegativeButton(R.string.abbrechen, null).show()
    }

    // ---------------------------------------------------------------- Koppeln

    private fun zeigeKoppeln(zurueck: Boolean) {
        inhalt.removeAllViews()
        val kopf = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        if (zurueck) {
            val z = ImageView(this).apply {
                setImageResource(R.drawable.ic_zurueck); setPadding(dp(11), dp(11), dp(11), dp(11))
                klickbar(this, 0xe6ffffff.toInt(), 14, GLAS_RAND)
                contentDescription = getString(R.string.abbrechen)
                setOnClickListener { koppelnZeigen = false; zeige() }
            }
            kopf.addView(z, LinearLayout.LayoutParams(dp(44), dp(44)).apply { marginEnd = dp(12) })
        }
        kopf.addView(text(getString(R.string.koppeln_titel), 24f, TEXT, true))
        inhalt.addView(kopf)

        // Dunkle Karte mit Scan-Rahmen
        val dunkel = FrameLayout(this).apply { background = flaeche(0xff232836.toInt(), 28) }
        val rahmen = ImageView(this).apply { setImageResource(R.drawable.ic_qr); imageTintList = ColorStateList.valueOf(0xff8fb3ff.toInt()) }
        dunkel.addView(rahmen, FrameLayout.LayoutParams(dp(96), dp(96), Gravity.CENTER).apply { bottomMargin = dp(40) })
        val scan = text(getString(R.string.koppeln_scannen), 16f, Color.WHITE, true).apply {
            gravity = Gravity.CENTER
            background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(0xff5b67f0.toInt(), 0xff8b5cf6.toInt())).apply { cornerRadius = dp(18).toFloat() }
            isClickable = true; isFocusable = true
            setOnClickListener { scannen() }
        }
        dunkel.addView(scan, FrameLayout.LayoutParams(-1, dp(54), Gravity.BOTTOM).apply { setMargins(dp(18), 0, dp(18), dp(18)) })
        inhalt.addView(dunkel, lp(-1, dp(260), 0f, dp(18)))

        val schritte = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; background = flaeche(GLAS, 24, GLAS_RAND); setPadding(dp(18), dp(18), dp(18), dp(18))
        }
        listOf(R.string.koppeln_schritt1, R.string.koppeln_schritt2, R.string.koppeln_schritt3).forEachIndexed { i, s ->
            val z = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            z.addView(text("${i + 1}", 13f, AKZENT, true).apply { gravity = Gravity.CENTER; background = flaeche(0xffeceef8.toInt(), 99) },
                LinearLayout.LayoutParams(dp(28), dp(28)).apply { marginEnd = dp(12) })
            z.addView(text(getString(s), 14f, 0xff3a3f5a.toInt()).apply { includeFontPadding = true; setLineSpacing(dp(2).toFloat(), 1f) },
                LinearLayout.LayoutParams(0, -2, 1f))
            schritte.addView(z, lp(-1, -2, 0f, if (i > 0) dp(14) else 0))
        }
        inhalt.addView(schritte, lp(-1, -2, 0f, dp(16)))

        val server = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; klickbar(this, GLAS, 24, GLAS_RAND); setPadding(dp(18), dp(16), dp(18), dp(16))
            setOnClickListener { scannen() }
        }
        server.addView(text(getString(R.string.server_koppeln), 15f, TEXT, true))
        server.addView(text(getString(R.string.server_koppeln_text), 12f, LEISE).apply { setPadding(0, dp(4), 0, 0) })
        inhalt.addView(server, lp(-1, -2, 0f, dp(16)))

        inhalt.addView(View(this), lp(-1, 0, 1f))
        inhalt.addView(text(getString(R.string.nur_gekoppelt), 12f, LEISE).apply { gravity = Gravity.CENTER }, lp(-1, -2))
    }

    private fun scannen() {
        scanner.launch(ScanOptions().apply {
            setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            setPrompt(getString(R.string.scan_hinweis))
            setBeepEnabled(false)
            setOrientationLocked(true)
        })
    }

    private fun gescannt(text: String) {
        if (text.startsWith("https://")) {
            val l = StudioLink.aus(text)
            if (l == null || l.fingerabdruck.length != 64) { Toast.makeText(this, R.string.kein_studio_code, Toast.LENGTH_LONG).show(); return }
            if (sender?.aktiv == true) kameraStoppen()
            speicher.studio = l.text()
            bereich = "kamera"; zeige()
            Toast.makeText(this, R.string.kamera_gekoppelt, Toast.LENGTH_SHORT).show()
            return
        }
        val d = Code.lies(text)
        if (d == null) { Toast.makeText(this, R.string.kein_code, Toast.LENGTH_LONG).show(); return }
        when (d.optString("typ")) {
            "pc" -> {
                val pc = runCatching { Pc.aus(d) }.getOrNull() ?: return
                arbeit.execute {
                    val (r, _) = Netz.direkt(pc, "POST", "/hallo", JSONObject().put("handy", Build.MODEL), 3000)
                    haupt.post {
                        if (r.ok) {
                            speicher.speichere(pc.copy(name = r.daten.optString("name").ifEmpty { pc.name }))
                            koppelnZeigen = false; an = null; weg = "suche"
                            Toast.makeText(this, getString(R.string.gekoppelt, pc.name), Toast.LENGTH_LONG).show()
                            zeige(); pruefen()
                        } else Toast.makeText(this, R.string.pc_nicht_erreicht, Toast.LENGTH_LONG).show()
                    }
                }
            }
            "server" -> {
                val s = runCatching { Server.aus(d) }.getOrNull() ?: return
                val pc = speicher.pc()
                arbeit.execute {
                    val r = Netz.server(s, "/status", JSONObject().put("adressen", JSONArray(pc?.adressen ?: emptyList<String>()))
                        .put("port", pc?.port ?: 47110))
                    haupt.post {
                        if (r.ok) {
                            speicher.server = s
                            Toast.makeText(this, R.string.server_gekoppelt, Toast.LENGTH_LONG).show()
                            aktualisiere(); pruefen()
                        } else {
                            val grund = r.daten.optString("fehler").ifEmpty { "HTTP ${r.status}" }
                            Toast.makeText(this, getString(R.string.server_fehler, grund), Toast.LENGTH_LONG).show()
                        }
                    }
                }
            }
            else -> Toast.makeText(this, R.string.kein_code, Toast.LENGTH_LONG).show()
        }
    }

    // ---------------------------------------------------------------- Vorschau (nur für Bildschirmfotos im Build)

    private fun zeigeDemo() {
        val pc = Pc("demo", "Gaming-PC", "x", listOf("192.168.4.35"), 47110, "aa:bb:cc:dd:ee:ff")
        if (speicher.pcs.none { it.id == "demo" }) speicher.speichere(pc)
        when (demo) {
            "koppeln" -> { bereich = "pc"; koppelnZeigen = true; zeigeKoppeln(true); leisteUnten() }
            "an" -> {
                koppelnZeigen = false; an = true; weg = "server"
                stand = JSONObject().put("laufzeit", 7500).put("gpu_temp", 41).put("cpu", 6).put("ram_belegt", 2_400_000_000L)
                bereich = "pc"; zeigeHaupt(pc); leisteUnten()
            }
            "kamera" -> { bereich = "kamera"; koppelnZeigen = false; zeige() }
            "kamera-koppeln" -> { bereich = "kamera"; speicher.studio = null; demo = null; zeige(); demo = "kamera-koppeln" }
            "entsperren" -> {
                koppelnZeigen = false; an = true; weg = "heim"
                stand = JSONObject().put("laufzeit", 3600).put("gpu_temp", 38).put("cpu", 4).put("ram_belegt", 2_100_000_000L)
                    .put("aktionen", JSONArray(listOf("sperren", "entsperren")))
                neueFassung = NeueFassung(999, "1.0.999", "", 0)
                bereich = "pc"; zeigeHaupt(pc); leisteUnten()
            }
            "weckt" -> { koppelnZeigen = false; an = false; weg = "heim"; weckenBis = System.currentTimeMillis() + 600_000; bereich = "pc"; zeigeHaupt(pc); leisteUnten() }
            else -> { koppelnZeigen = false; an = false; weg = "heim"; bereich = "pc"; zeigeHaupt(pc); leisteUnten() }
        }
    }
}
