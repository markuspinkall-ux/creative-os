package de.gibeonos.remote

import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.graphics.drawable.Drawable
import android.view.MotionEvent
import android.view.View
import android.view.accessibility.AccessibilityNodeInfo
import androidx.core.content.ContextCompat

/** „Zum Einschalten schieben“: Kugel nach rechts ziehen – erst ganz rechts wird ausgelöst.
 *  Mit TalkBack reicht ein Doppeltippen (Klick). */
class SchiebeKnopf(ctx: Context) : View(ctx) {
    var text = ""
        set(v) { field = v; contentDescription = v; invalidate() }
    var farben = intArrayOf(0xff5b67f0.toInt(), 0xff8b5cf6.toInt())
        set(v) { field = v; shader = null; invalidate() }
    var beiFertig: (() -> Unit)? = null

    private val d = resources.displayMetrics.density
    private var anteil = 0f                    // 0 … 1
    private var ziehtVon = -1f
    private var shader: Shader? = null
    private val bahn = Paint(Paint.ANTI_ALIAS_FLAG)
    private val kugel = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xffffffff.toInt(); setShadowLayer(8 * d, 0f, 3 * d, 0x40000000) }
    private val schrift = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xffffffff.toInt(); textSize = 15 * d; typeface = Typeface.create("sans-serif-medium", Typeface.BOLD)
        textAlign = Paint.Align.CENTER
    }
    private val symbol: Drawable? = ContextCompat.getDrawable(ctx, R.drawable.ic_power_blau)

    init {
        isClickable = true
        isFocusable = true
        setLayerType(LAYER_TYPE_SOFTWARE, null)   // Schatten der Kugel
        setOnClickListener { if (ziehtVon < 0) beiFertig?.invoke() }
    }

    override fun onMeasure(w: Int, h: Int) {
        setMeasuredDimension(MeasureSpec.getSize(w), (68 * d).toInt())
    }

    private val rand get() = 6 * d
    private val kugelD get() = height - 2 * rand
    private val weg get() = width - 2 * rand - kugelD

    override fun onDraw(c: Canvas) {
        val r = height / 2f
        if (shader == null) shader = LinearGradient(0f, 0f, width.toFloat(), 0f, farben[0], farben[1], Shader.TileMode.CLAMP)
        bahn.shader = shader
        c.drawRoundRect(RectF(0f, 0f, width.toFloat(), height.toFloat()), r, r, bahn)
        schrift.alpha = (255 * (1 - anteil * 1.4f).coerceIn(0f, 1f)).toInt()
        val tx = (rand + kugelD + width - rand) / 2f
        c.drawText(text, tx, height / 2f - (schrift.descent() + schrift.ascent()) / 2, schrift)
        val x = rand + weg * anteil
        c.drawCircle(x + kugelD / 2, height / 2f, kugelD / 2, kugel)
        symbol?.let {
            val s = (26 * d).toInt()
            val l = (x + kugelD / 2 - s / 2).toInt(); val t = (height / 2 - s / 2)
            it.setBounds(l, t, l + s, t + s); it.draw(c)
        }
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (!isEnabled) return false
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                val x = rand + weg * anteil
                if (e.x < x - 10 * d || e.x > x + kugelD + 10 * d) return false   // nur an der Kugel greifen
                ziehtVon = e.x - weg * anteil
                parent?.requestDisallowInterceptTouchEvent(true)
                return true
            }
            MotionEvent.ACTION_MOVE -> {
                if (ziehtVon < 0) return false
                anteil = ((e.x - ziehtVon) / weg).coerceIn(0f, 1f)
                invalidate()
                return true
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                if (ziehtVon < 0) return false
                ziehtVon = -1f
                if (anteil > 0.88f && e.actionMasked == MotionEvent.ACTION_UP) {
                    anteil = 1f; invalidate()
                    performHapticFeedback(HAPTIC_FEEDBACK_ENABLED)
                    beiFertig?.invoke()
                    postDelayed({ zurueck() }, 450)
                } else zurueck()
                return true
            }
        }
        return false
    }

    fun zurueck() {
        ValueAnimator.ofFloat(anteil, 0f).apply {
            duration = 220
            addUpdateListener { anteil = it.animatedValue as Float; invalidate() }
            start()
        }
    }

    override fun onInitializeAccessibilityNodeInfo(info: AccessibilityNodeInfo) {
        super.onInitializeAccessibilityNodeInfo(info)
        info.className = "android.widget.Button"
    }
}
