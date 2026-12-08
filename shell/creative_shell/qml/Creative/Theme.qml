pragma Singleton
import QtQuick
import QtCore

// Design von Gibeon OS – alle Farben und Maße an einer Stelle.
// „Graphit“ (dunkel) oder „Porzellan“ (hell), dazu eine Akzentfarbe.
// Gewählt wird in den Einstellungen → Darstellung (Datei ~/.config/creative-os/look.conf).
QtObject {
    id: theme

    property Settings look: Settings {
        location: StandardPaths.writableLocation(StandardPaths.ConfigLocation) + "/creative-os/look.conf"
        category: "Look"
        property string design: "graphit"
        property string accent: "blau"
        // Systemsteuerung › Darstellung: Flächen in der Akzentfarbe tönen (1/0),
        // Deckkraft des Startmenüs 10–100 %, 0 = Standard
        property int accentTint: 1
        property int menuOpacity: 0
    }
    readonly property bool light: look.design === "porzellan"
    readonly property string accentName: ["blau", "gruen", "orange", "lila", "grau"].indexOf(look.accent) >= 0 ? look.accent : "blau"

    // Tönung in der Akzentfarbe (wie look.tinted in Python): Farbton der Akzentfarbe, Sättigung und
    // Helligkeit des Designs – Blau = unverändert, Grau = neutral grau.
    readonly property var surfaceTint: look.accentTint === 0 ? null
                                : ({ "gruen": 164, "orange": 24, "lila": 260, "grau": "grau" })[accentName]
    readonly property real menuOpacity: look.menuOpacity >= 10 && look.menuOpacity <= 100 ? look.menuOpacity / 100 : 0
    function hueTint(c, t) {
        if (t === null || t === undefined)
            return c
        const col = Qt.lighter(c, 1.0)     // Text wie "#12151b" → Farbe (mit hslLightness)
        if (t === "grau")
            return Qt.hsla(0, 0, col.hslLightness, col.a)
        return Qt.hsla(t / 360, Math.max(0, col.hslSaturation), col.hslLightness, col.a)
    }
    // Hintergrund des Startmenüs: Glas des Designs, auf Wunsch eigener Farbton und eigene Deckkraft
    function menuBackground(blur) {
        const base = blur ? Qt.rgba(glass.r, glass.g, glass.b, 0.62) : glassSolid
        const c = hueTint(base, surfaceTint)
        return Qt.rgba(c.r, c.g, c.b, menuOpacity > 0 ? menuOpacity : base.a)
    }

    // Flächen
    readonly property color ground: hueTint(light ? "#e9eef6" : "#12151b", surfaceTint)
    readonly property color surface: hueTint(light ? "#ffffff" : "#1c2029", surfaceTint)
    readonly property color footer: hueTint(light ? "#f4f6fa" : "#171a22", surfaceTint)
    readonly property color raised: hueTint(light ? "#eef1f6" : "#232836", surfaceTint)
    readonly property color bar: light ? Qt.rgba(1, 1, 1, 0.86) : Qt.rgba(26 / 255, 30 / 255, 38 / 255, 0.94)
    readonly property color track: light ? "#cdd5e2" : "#3a4252"
    // Fluid-Glas: durchscheinend; KWin zeichnet den Hintergrund dahinter weich.
    // Ohne Weichzeichnen (glassSolid) etwas dichter, damit Schrift lesbar bleibt.
    readonly property color glass: light ? Qt.rgba(1, 1, 1, 0.52) : Qt.rgba(28 / 255, 33 / 255, 46 / 255, 0.50)
    readonly property color glassSolid: light ? Qt.rgba(1, 1, 1, 0.82) : Qt.rgba(26 / 255, 30 / 255, 40 / 255, 0.86)
    readonly property color glassEdge: light ? Qt.rgba(1, 1, 1, 0.85) : Qt.rgba(1, 1, 1, 0.13)
    readonly property color glassShine: light ? Qt.rgba(1, 1, 1, 0.95) : Qt.rgba(1, 1, 1, 0.20)
    // Kristall-Glanz (GlassSheen): dezent – Glanz an der Oberkante und feiner Lichtstreif
    readonly property real sheenTop: light ? 0.30 : 0.06
    readonly property real sheenStreak: light ? 0.16 : 0.035

    // Schrift: eine einheitliche Farbe (Graphit: weiß-blau, Porzellan: dunkles Blaugrau)
    readonly property color text: light ? "#1c2433" : "#dce6ff"
    readonly property color textMuted: light ? Qt.rgba(28 / 255, 36 / 255, 51 / 255, 0.62)
                                             : Qt.rgba(220 / 255, 230 / 255, 255 / 255, 0.6)

    // Akzente
    readonly property var accents: ({
        "blau":   { dark: "#8fb3ff", light: "#3d6fe0" },
        "gruen":  { dark: "#6fdcc0", light: "#1f9e7f" },
        "orange": { dark: "#ffb07a", light: "#d9773a" },
        "lila":   { dark: "#c3a6ff", light: "#7c4ddb" },
        "grau":   { dark: "#444448", light: "#505055" }
    })
    readonly property color accent: light ? accents[accentName].light : accents[accentName].dark
    readonly property color accentText: light || accentName === "grau" ? (light ? "#ffffff" : "#eef1f6") : "#12151b"
    readonly property color flame: light ? "#d9773a" : "#ffb07a"
    readonly property color ok: light ? "#1f9e7f" : "#6fdcc0"

    // Zustände: auf Graphit helle, auf Porzellan dunkle Schleier
    function tint(alpha) { return light ? Qt.rgba(20 / 255, 30 / 255, 50 / 255, alpha * 0.9) : Qt.rgba(1, 1, 1, alpha) }
    readonly property color hairline: tint(0.08)
    readonly property color hover: tint(0.07)
    readonly property color pressed: tint(0.12)
    readonly property color subtle: tint(0.04)

    // Symbole: hell auf Graphit, dunkel auf Porzellan
    readonly property string iconDir: light ? "icons-light/" : "icons/"

    // Schrift (unter Linux liefert "Liberation Sans" die Arial-Maße)
    readonly property string fontFamily: "Arial"

    // Rundungen
    readonly property int radiusBar: 18
    readonly property int radiusMenu: 18
    readonly property int radiusButton: 12
    readonly property int radiusRow: 10
}
