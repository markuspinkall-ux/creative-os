package de.gibeonos.remote

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.hardware.camera2.CameraCaptureSession
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraDevice
import android.hardware.camera2.CameraManager
import android.hardware.camera2.CaptureRequest
import android.media.MediaCodec
import android.media.MediaCodecInfo
import android.media.MediaFormat
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.util.Range
import android.util.Size
import android.view.OrientationEventListener
import android.view.Surface
import android.view.TextureView
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString.Companion.toByteString
import org.json.JSONObject
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import java.util.concurrent.TimeUnit
import javax.net.ssl.SSLContext
import javax.net.ssl.X509TrustManager

/** Verbindung zu einer Handy-Ebene in Gibeon Studio (aus dem QR-Code: https://IP:8766/?e=…&k=…&f=…). */
data class StudioLink(val host: String, val port: Int, val ebene: String, val schluessel: String, val fingerabdruck: String) {
    val ws get() = "wss://$host:$port/ws?e=${Uri.encode(ebene)}&k=${Uri.encode(schluessel)}"

    fun text() = "https://$host:$port/?e=${Uri.encode(ebene)}&k=${Uri.encode(schluessel)}" +
        if (fingerabdruck.isNotEmpty()) "&f=$fingerabdruck" else ""

    companion object {
        fun aus(text: String): StudioLink? {
            val u = runCatching { Uri.parse(text.trim()) }.getOrNull() ?: return null
            if (u.scheme != "https" || u.host.isNullOrEmpty()) return null
            val e = u.getQueryParameter("e") ?: return null
            val k = u.getQueryParameter("k") ?: return null
            val f = (u.getQueryParameter("f") ?: "").lowercase().filter { it in "0123456789abcdef" }
            return StudioLink(u.host!!, if (u.port > 0) u.port else 8766, e, k, f)
        }
    }
}

/**
 * Kamera → H.264 (MediaCodec, Grafik des Handys) → WebSocket → Gibeon Studio.
 *
 * Das Bild geht so an Studio, wie der Sensor es liefert; dazu die nötige Drehung („drehung“), damit Studio es
 * aufrichtet. Dreht man das Handy, meldet die App die neue Drehung mit einem Schlüsselbild – Studio stellt
 * die Ebene dann selbst auf Hoch- oder Querformat um. Das Zertifikat von Studio ist selbst erzeugt; die App
 * vertraut nur genau dem, dessen Fingerabdruck im QR-Code steht.
 */
class KameraSender(
    private val ctx: Context,
    private val vorschau: TextureView,
    private val beiZustand: (zustand: String, bilderProSekunde: Int) -> Unit,
) {
    private val FPS = 30
    private var link: StudioLink? = null
    private var vorne = false
    private var breite = 1920

    private var faden: HandlerThread? = null
    private var hand: Handler? = null
    private val haupt = Handler(Looper.getMainLooper())
    private var kamera: CameraDevice? = null
    private var sitzung: CameraCaptureSession? = null
    private var kodierer: MediaCodec? = null
    private var eingang: Surface? = null
    private var ws: WebSocket? = null
    private var client: OkHttpClient? = null
    private var groesse = Size(1920, 1080)
    private var sensor = 90
    private var drehung = 0
    private var konfig: ByteArray? = null
    @Volatile private var laeuft = false
    @Volatile private var offen = false
    @Volatile private var aufSchluesselbildWarten = true
    private var gesendet = 0
    private var seit = System.currentTimeMillis()

    private val lage = object : OrientationEventListener(ctx) {
        override fun onOrientationChanged(grad: Int) {
            if (grad == ORIENTATION_UNKNOWN || !laeuft) return
            val neu = neueDrehung(grad) ?: return
            if (neu != drehung) { drehung = neu; hand?.post { infoSenden() } }
        }
    }

    val aktiv get() = laeuft

    fun starte(l: StudioLink, frontkamera: Boolean, b: Int) {
        stoppe()
        link = l; vorne = frontkamera; breite = b
        laeuft = true
        faden = HandlerThread("gibeon-kamera").apply { start() }
        hand = Handler(faden!!.looper)
        melde("verbindet")
        if (vorschau.isAvailable) hand?.post { oeffne() }
        else vorschau.surfaceTextureListener = object : TextureView.SurfaceTextureListener {
            override fun onSurfaceTextureAvailable(s: SurfaceTexture, w: Int, h: Int) { hand?.post { oeffne() } }
            override fun onSurfaceTextureSizeChanged(s: SurfaceTexture, w: Int, h: Int) { anpassen() }
            override fun onSurfaceTextureDestroyed(s: SurfaceTexture) = true
            override fun onSurfaceTextureUpdated(s: SurfaceTexture) {}
        }
        if (lage.canDetectOrientation()) lage.enable()
    }

    fun stoppe() {
        laeuft = false
        lage.disable()
        runCatching { sitzung?.close() }; sitzung = null
        runCatching { kamera?.close() }; kamera = null
        runCatching { kodierer?.stop() }; runCatching { kodierer?.release() }; kodierer = null
        runCatching { eingang?.release() }; eingang = null
        runCatching { ws?.close(1000, null) }; ws = null; offen = false
        client?.dispatcher?.executorService?.shutdown(); client = null
        faden?.quitSafely(); faden = null; hand = null
        konfig = null
    }

    // ---------------------------------------------------------------- Kamera und Kodierer

    @SuppressLint("MissingPermission")
    private fun oeffne() {
        if (!laeuft) return
        val cm = ctx.getSystemService(Context.CAMERA_SERVICE) as CameraManager
        val richtung = if (vorne) CameraCharacteristics.LENS_FACING_FRONT else CameraCharacteristics.LENS_FACING_BACK
        val id = cm.cameraIdList.firstOrNull { cm.getCameraCharacteristics(it).get(CameraCharacteristics.LENS_FACING) == richtung }
            ?: cm.cameraIdList.firstOrNull()
        if (id == null) { melde("keine_kamera"); return }
        val ch = cm.getCameraCharacteristics(id)
        sensor = ch.get(CameraCharacteristics.SENSOR_ORIENTATION) ?: 90
        val karte = ch.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP)
        val moeglich = karte?.getOutputSizes(MediaCodec::class.java)?.toList().orEmpty()
        // 16:9 so nah wie möglich an der gewünschten Breite (1920 oder 1280)
        groesse = moeglich.filter { it.width * 9 == it.height * 16 && it.width <= breite }.maxByOrNull { it.width }
            ?: moeglich.filter { it.width <= breite }.maxByOrNull { it.width * it.height } ?: Size(1280, 720)
        drehung = neueDrehung(0) ?: 0
        try {
            starteKodierer()
        } catch (e: Exception) { melde("kodierer"); return }
        haupt.post { anpassen() }
        verbinde()
        try {
            cm.openCamera(id, object : CameraDevice.StateCallback() {
                override fun onOpened(c: CameraDevice) { kamera = c; sitzungStarten(c) }
                override fun onDisconnected(c: CameraDevice) { c.close(); if (kamera == c) kamera = null }
                override fun onError(c: CameraDevice, fehler: Int) { c.close(); kamera = null; melde("keine_kamera") }
            }, hand)
        } catch (e: Exception) { melde("keine_kamera") }
    }

    private fun starteKodierer() {
        val f = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, groesse.width, groesse.height).apply {
            setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface)
            setInteger(MediaFormat.KEY_BIT_RATE, (groesse.width * groesse.height * FPS * 0.13).toInt().coerceIn(2_500_000, 12_000_000))
            setInteger(MediaFormat.KEY_FRAME_RATE, FPS)
            setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1)
            setInteger(MediaFormat.KEY_PRIORITY, 0)            // Echtzeit
        }
        val k = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_VIDEO_AVC)
        k.setCallback(object : MediaCodec.Callback() {
            override fun onInputBufferAvailable(c: MediaCodec, i: Int) {}
            override fun onOutputBufferAvailable(c: MediaCodec, i: Int, info: MediaCodec.BufferInfo) {
                val puffer = runCatching { c.getOutputBuffer(i) }.getOrNull()
                if (puffer != null && info.size > 0) {
                    val daten = ByteArray(info.size)
                    puffer.position(info.offset); puffer.get(daten)
                    paket(daten, info.flags)
                }
                runCatching { c.releaseOutputBuffer(i, false) }
            }
            override fun onError(c: MediaCodec, e: MediaCodec.CodecException) { melde("kodierer") }
            override fun onOutputFormatChanged(c: MediaCodec, format: MediaFormat) {}
        }, hand)
        k.configure(f, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE)
        eingang = k.createInputSurface()
        k.start()
        kodierer = k
    }

    @Suppress("DEPRECATION")
    private fun sitzungStarten(c: CameraDevice) {
        val tex = vorschau.surfaceTexture ?: return
        tex.setDefaultBufferSize(groesse.width, groesse.height)
        val bild = Surface(tex)
        val ziele = listOfNotNull(bild, eingang)
        c.createCaptureSession(ziele, object : CameraCaptureSession.StateCallback() {
            override fun onConfigured(s: CameraCaptureSession) {
                sitzung = s
                val r = c.createCaptureRequest(CameraDevice.TEMPLATE_RECORD).apply {
                    ziele.forEach { addTarget(it) }
                    set(CaptureRequest.CONTROL_AE_TARGET_FPS_RANGE, Range(FPS, FPS))
                }
                runCatching { s.setRepeatingRequest(r.build(), null, hand) }
            }
            override fun onConfigureFailed(s: CameraCaptureSession) { melde("keine_kamera") }
        }, hand)
    }

    /** Vorschau auf dem Handy: bildfüllend, ohne Verzerrung (die App steht immer hochkant). */
    fun anpassen() {
        val w = vorschau.width.toFloat(); val h = vorschau.height.toFloat()
        if (w <= 0 || h <= 0) return
        val inhalt = groesse.height.toFloat() / groesse.width      // Breite/Höhe des aufgerichteten Bildes
        val sicht = w / h
        val m = Matrix()
        if (sicht > inhalt) m.setScale(1f, sicht / inhalt, w / 2, h / 2) else m.setScale(inhalt / sicht, 1f, w / 2, h / 2)
        if (vorne) m.postScale(-1f, 1f, w / 2, h / 2)              // Selfie wie im Spiegel (nur auf dem Handy)
        vorschau.setTransform(m)
    }

    /** Drehung, die Studio noch anwenden muss (wie bei JPEG_ORIENTATION) – gerundet, mit etwas Spiel. */
    private fun neueDrehung(grad: Int): Int? {
        val g = ((grad + 45) / 90 * 90) % 360
        // nahe an der Grenze zwischen zwei Lagen nichts ändern (kein Flattern): höchstens 30° daneben
        val d = Math.abs(grad - g) % 360
        if (minOf(d, 360 - d) > 30) return null
        val geraet = if (vorne) -g else g
        return (sensor + geraet + 360) % 360
    }

    // ---------------------------------------------------------------- Netz

    private fun verbinde() {
        val l = link ?: return
        if (!laeuft) return
        val vertrauen = Vertrauen(l.fingerabdruck)
        val ssl = SSLContext.getInstance("TLS").apply { init(null, arrayOf(vertrauen), SecureRandom()) }
        client = OkHttpClient.Builder()
            .sslSocketFactory(ssl.socketFactory, vertrauen)
            .hostnameVerifier { _, _ -> true }        // Studio hat ein eigenes Zertifikat: geprüft wird der Fingerabdruck
            .pingInterval(5, TimeUnit.SECONDS)
            .connectTimeout(5, TimeUnit.SECONDS)
            .build()
        ws = client!!.newWebSocket(Request.Builder().url(l.ws).header("User-Agent", "Gibeon OS App (Android)").build(),
            object : WebSocketListener() {
                override fun onOpen(s: WebSocket, r: Response) {
                    offen = true
                    hand?.post { infoSenden() }
                    melde("live")
                }
                override fun onFailure(s: WebSocket, t: Throwable, r: Response?) { getrennt(if (r?.code == 403) "abgelaufen" else "getrennt") }
                override fun onClosed(s: WebSocket, code: Int, grund: String) { getrennt("getrennt") }
            })
    }

    private fun getrennt(warum: String) {
        offen = false
        if (!laeuft) return
        melde(warum)
        if (warum == "abgelaufen") return
        hand?.postDelayed({ if (laeuft && !offen) { client?.dispatcher?.executorService?.shutdown(); verbinde() } }, 1500)
    }

    /** Größe und Drehung an Studio – mit neuer Kennung, damit Studio den Dekoder neu aufsetzt. */
    private fun infoSenden() {
        val s = ws ?: return
        if (!offen) return
        s.send(JSONObject().put("neu", "${System.currentTimeMillis()}${(Math.random() * 1e6).toInt()}")
            .put("breite", groesse.width).put("hoehe", groesse.height).put("codec", "avc1").put("drehung", drehung).toString())
        schluesselbild()
    }

    private fun schluesselbild() {
        aufSchluesselbildWarten = true
        runCatching { kodierer?.setParameters(Bundle().apply { putInt(MediaCodec.PARAMETER_KEY_REQUEST_SYNC_FRAME, 0) }) }
    }

    private fun paket(daten: ByteArray, flags: Int) {
        if (flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG != 0) { konfig = daten; return }
        val s = ws ?: return
        if (!offen) return
        val schluessel = flags and MediaCodec.BUFFER_FLAG_KEY_FRAME != 0
        if (aufSchluesselbildWarten && !schluessel) return
        // Stau im WLAN: Bilder auslassen statt Verzögerung aufbauen, dann mit einem Schlüsselbild weiter
        if (s.queueSize() > 1_500_000) { schluesselbild(); return }
        aufSchluesselbildWarten = false
        val k = konfig
        s.send((if (schluessel && k != null) k + daten else daten).toByteString())
        gesendet++
        val jetzt = System.currentTimeMillis()
        if (jetzt - seit >= 1000) { melde("live", (gesendet * 1000 / (jetzt - seit)).toInt()); gesendet = 0; seit = jetzt }
    }

    private fun melde(zustand: String, bps: Int = 0) = haupt.post { beiZustand(zustand, bps) }

    /** Vertraut nur dem Zertifikat mit dem Fingerabdruck aus dem QR-Code. */
    private class Vertrauen(private val erwartet: String) : X509TrustManager {
        override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) = throw CertificateException()
        override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
            val f = MessageDigest.getInstance("SHA-256").digest(chain[0].encoded).joinToString("") { "%02x".format(it) }
            if (erwartet.isEmpty() || f != erwartet) throw CertificateException("fremdes Zertifikat")
        }
        override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
    }
}
