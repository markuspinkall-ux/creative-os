"""Kataloge für Cut: Effekte, Übergänge und Titelvorlagen.

Jeder Effekt ist ein MLT-Filter (dieselben Bausteine wie in Kdenlive und Shotcut). Ein Parameter
beschreibt, wie der Wert aus der Oberfläche in die MLT-Eigenschaft kommt; „animierbar“ heißt, dass
der Wert Keyframes haben kann (MLT-Animationen „0=…;30=…“).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Param:
    key: str                     # Schlüssel im Projekt
    label: str
    prop: str                    # MLT-Eigenschaft
    lo: float = 0.0
    hi: float = 1.0
    default: float = 0.0
    kind: str = "slider"         # slider | check | color | file | choice
    unit: str = ""
    step: float = 0.01
    animatable: bool = True
    choices: tuple = ()          # (wert, Anzeige) für choice
    scale: float = 1.0           # Anzeigewert × scale = MLT-Wert


@dataclass(frozen=True)
class Effect:
    key: str
    name: str
    category: str
    service: str
    params: tuple = ()
    fixed: dict = field(default_factory=dict)    # feste MLT-Eigenschaften
    audio: bool = False
    hint: str = ""


CAT_COLOR = tr("Farbe")
CAT_BLUR = tr("Schärfe & Unschärfe")
CAT_IMAGE = tr("Bild")
CAT_STYLE = tr("Stil")
CAT_KEY = tr("Freistellen")
CAT_AUDIO = tr("Ton")

EFFECTS = (
    # ---- Farbe -------------------------------------------------------------------------------
    Effect("farbrad", tr("Farbkorrektur (Lift · Gamma · Gain)"), CAT_COLOR, "lift_gamma_gain", (
        Param("lift_r", "Lift R", "lift_r", -0.5, 0.5, 0.0), Param("lift_g", "Lift G", "lift_g", -0.5, 0.5, 0.0),
        Param("lift_b", "Lift B", "lift_b", -0.5, 0.5, 0.0),
        Param("gamma_r", "Gamma R", "gamma_r", 0.2, 3.0, 1.0), Param("gamma_g", "Gamma G", "gamma_g", 0.2, 3.0, 1.0),
        Param("gamma_b", "Gamma B", "gamma_b", 0.2, 3.0, 1.0),
        Param("gain_r", "Gain R", "gain_r", 0.0, 3.0, 1.0), Param("gain_g", "Gain G", "gain_g", 0.0, 3.0, 1.0),
        Param("gain_b", "Gain B", "gain_b", 0.0, 3.0, 1.0),
    ), hint=tr("Schatten, Mitten und Lichter getrennt einfärben – mit den Farbrädern")),
    Effect("eq", tr("Helligkeit, Kontrast, Sättigung"), CAT_COLOR, "avfilter.eq", (
        Param("helligkeit", tr("Helligkeit"), "av.brightness", -1, 1, 0),
        Param("kontrast", tr("Kontrast"), "av.contrast", 0, 3, 1),
        Param("saettigung", tr("Sättigung"), "av.saturation", 0, 3, 1),
        Param("gamma", "Gamma", "av.gamma", 0.1, 4, 1),
    )),
    Effect("temperatur", tr("Farbtemperatur"), CAT_COLOR, "avfilter.colortemperature", (
        Param("kelvin", tr("Temperatur"), "av.temperature", 2000, 12000, 6500, unit=" K", step=50),
        Param("mix", tr("Stärke"), "av.mix", 0, 1, 1),
    )),
    Effect("vibrance", tr("Lebendigkeit"), CAT_COLOR, "avfilter.vibrance", (
        Param("staerke", tr("Stärke"), "av.intensity", -2, 2, 0.5),
    )),
    Effect("lut", tr("LUT anwenden (.cube)"), CAT_COLOR, "avfilter.lut3d", (
        Param("datei", tr("LUT-Datei"), "av.file", kind="file", animatable=False),
    ), hint=tr("Fertige Looks aus Kameras oder dem Internet (.cube, .3dl)")),
    Effect("sw", tr("Schwarzweiß"), CAT_COLOR, "avfilter.hue", (), {"av.s": "0"}),
    Effect("sepia", "Sepia", CAT_COLOR, "sepia", ()),
    Effect("negativ", tr("Negativ"), CAT_COLOR, "avfilter.negate", ()),
    # ---- Schärfe & Unschärfe ------------------------------------------------------------------
    Effect("weich", tr("Weichzeichnen"), CAT_BLUR, "avfilter.gblur", (
        Param("staerke", tr("Stärke"), "av.sigma", 0, 60, 8, step=0.5),
    )),
    Effect("schaerfen", tr("Schärfen"), CAT_BLUR, "avfilter.unsharp", (
        Param("staerke", tr("Stärke"), "av.luma_amount", -2, 5, 1.2),
    )),
    Effect("entrauschen", tr("Bildrauschen entfernen"), CAT_BLUR, "avfilter.hqdn3d", (
        Param("staerke", tr("Stärke"), "av.luma_spatial", 0, 20, 4, step=0.5),
    )),
    Effect("pixel", tr("Verpixeln"), CAT_BLUR, "frei0r.pixeliz0r", (
        Param("x", tr("Blockbreite"), "0", 0, 0.2, 0.03, step=0.002),
        Param("y", tr("Blockhöhe"), "1", 0, 0.2, 0.03, step=0.002),
    )),
    # ---- Bild ---------------------------------------------------------------------------------
    Effect("stabil", tr("Stabilisieren"), CAT_IMAGE, "avfilter.deshake", (
        Param("bereich", tr("Suchbereich"), "av.rx", 4, 64, 16, step=1, animatable=False),
    ), {"av.ry": "16", "av.edge": "mirror"}, hint=tr("Wackelige Aufnahmen beruhigen")),
    Effect("spiegeln", tr("Spiegeln (waagerecht)"), CAT_IMAGE, "avfilter.hflip", ()),
    Effect("kopf", tr("Spiegeln (senkrecht)"), CAT_IMAGE, "avfilter.vflip", ()),
    Effect("zuschnitt", tr("Zuschneiden"), CAT_IMAGE, "crop", (
        Param("links", tr("Links"), "left", 0, 1920, 0, unit=" px", step=1, animatable=False),
        Param("rechts", tr("Rechts"), "right", 0, 1920, 0, unit=" px", step=1, animatable=False),
        Param("oben", tr("Oben"), "top", 0, 1080, 0, unit=" px", step=1, animatable=False),
        Param("unten", tr("Unten"), "bottom", 0, 1080, 0, unit=" px", step=1, animatable=False),
    ), {"center": "0"}),
    Effect("vignette", tr("Vignette"), CAT_STYLE, "avfilter.vignette", (
        Param("winkel", tr("Stärke"), "av.angle", 0.1, 1.5, 0.63),
    )),
    Effect("leuchten", tr("Leuchten"), CAT_STYLE, "frei0r.glow", (
        Param("staerke", tr("Stärke"), "0", 0, 1, 0.3),
    )),
    Effect("altfilm", tr("Alter Film"), CAT_STYLE, "oldfilm", ()),
    Effect("koernung", tr("Filmkorn"), CAT_STYLE, "grain", (
        Param("menge", tr("Menge"), "noise", 0, 100, 30, step=1),
    )),
    # ---- Freistellen --------------------------------------------------------------------------
    Effect("chroma", tr("Greenscreen (Chroma-Key)"), CAT_KEY, "avfilter.chromakey", (
        Param("farbe", tr("Farbe"), "av.color", kind="color", default=0x00FF00, animatable=False),
        Param("aehnlich", tr("Toleranz"), "av.similarity", 0.01, 0.6, 0.15),
        Param("weich", tr("Weiche Kante"), "av.blend", 0, 0.5, 0.05),
    ), hint=tr("Grüne oder blaue Fläche durchsichtig machen – darunter liegende Spur scheint durch")),
    # ---- Ton ----------------------------------------------------------------------------------
    Effect("lautstaerke", tr("Lautstärke"), CAT_AUDIO, "volume", (
        Param("db", tr("Pegel"), "level", -40, 12, 0, unit=" dB", step=0.5),
    ), audio=True),
    Effect("panorama", tr("Links/Rechts"), CAT_AUDIO, "panner", (
        Param("lage", tr("Lage"), "start", 0, 1, 0.5),
    ), {"channel": "-1"}, audio=True),
    Effect("bass", tr("Bass"), CAT_AUDIO, "avfilter.bass", (
        Param("db", tr("Verstärkung"), "av.g", -20, 20, 6, unit=" dB", step=0.5),
    ), audio=True),
    Effect("hoehen", tr("Höhen"), CAT_AUDIO, "avfilter.treble", (
        Param("db", tr("Verstärkung"), "av.g", -20, 20, 4, unit=" dB", step=0.5),
    ), audio=True),
    Effect("normal", tr("Lautheit angleichen"), CAT_AUDIO, "avfilter.dynaudnorm", (), audio=True,
           hint=tr("Leise Stellen anheben, laute dämpfen – gut für Sprache")),
    Effect("tonrauschen", tr("Rauschen entfernen (Ton)"), CAT_AUDIO, "avfilter.afftdn", (
        Param("db", tr("Stärke"), "av.nr", 1, 60, 12, unit=" dB", step=1, animatable=False),
    ), audio=True),
    Effect("echo", tr("Hall"), CAT_AUDIO, "avfilter.aecho", (), {"av.in_gain": "0.8", "av.out_gain": "0.8",
                                                                 "av.delays": "60", "av.decays": "0.4"}, audio=True),
)
BY_KEY = {e.key: e for e in EFFECTS}

# ---- Übergänge (zwischen zwei Clips auf einer Spur) -------------------------------------------
# (Schlüssel, Name, MLT-Übergang, feste Eigenschaften). Luma-Wischblenden nutzen eingebaute Muster.
TRANSITIONS = (
    ("blende", tr("Überblenden"), "luma", {}),
    ("wisch_links", tr("Wischen nach links"), "luma", {"resource": "%luma01.pgm"}),
    ("wisch_rechts", tr("Wischen nach rechts"), "luma", {"resource": "%luma01.pgm", "invert": "1"}),
    ("wisch_oben", tr("Wischen nach oben"), "luma", {"resource": "%luma02.pgm"}),
    ("wisch_unten", tr("Wischen nach unten"), "luma", {"resource": "%luma02.pgm", "invert": "1"}),
    ("kreis", tr("Kreis"), "luma", {"resource": "%luma13.pgm"}),
    ("raute", tr("Raute"), "luma", {"resource": "%luma16.pgm"}),
    ("jalousie", tr("Jalousie"), "luma", {"resource": "%luma07.pgm"}),
    ("uhr", tr("Uhr"), "luma", {"resource": "%luma04.pgm"}),
    ("schach", tr("Schachbrett"), "luma", {"resource": "%luma11.pgm"}),
    ("weich_links", tr("Weich wischen"), "luma", {"resource": "%luma01.pgm", "softness": "0.4"}),
)
TRANSITION_BY_KEY = {t[0]: t for t in TRANSITIONS}

# ---- Titelvorlagen ----------------------------------------------------------------------------
TITLE_TEMPLATES = (
    ("gross", tr("Großer Titel"), {"text": tr("Dein Titel"), "groesse": 9.0, "y": 0.42, "gewicht": 800,
                                   "schatten": True}),
    ("unterzeile", tr("Bauchbinde"), {"text": tr("Name\nFunktion"), "groesse": 4.2, "x": 0.06, "y": 0.78,
                                     "ausrichtung": "links", "kasten": True, "gewicht": 700}),
    ("untertitel", tr("Untertitel"), {"text": tr("Untertitel"), "groesse": 4.0, "y": 0.86, "kasten": True,
                                      "kastenfarbe": "#000000", "kastendeckung": 0.55, "gewicht": 600}),
    ("abspann", tr("Abspann"), {"text": tr("Regie\nKamera\nSchnitt"), "groesse": 4.6, "y": 0.5, "gewicht": 600,
                                "bewegung": "hoch"}),
    ("kapitel", tr("Kapitel"), {"text": tr("Kapitel 1"), "groesse": 6.5, "y": 0.5, "gewicht": 300,
                                "buchstabenabstand": 12, "bewegung": "blende"}),
)
TITLE_BY_KEY = {t[0]: t for t in TITLE_TEMPLATES}
