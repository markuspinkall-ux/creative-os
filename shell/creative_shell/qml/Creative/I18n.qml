pragma Singleton
import QtQuick
import "I18nData.js" as Data

// Übersetzungen für alle Gibeon-Oberflächen.
//   Text { text: I18n.tr("Abbrechen") }
//   I18n.tr("%1 Sender").arg(n)          – Platzhalter wie bei qsTr
// Quelle sind die deutschen Texte; die Übersetzungen stehen in i18n/<sprache>.json im Projekt
// und werden mit „python3 tools/i18n.py --js“ nach I18nData.js übernommen.
// Sprache: Systemsprache (LANG/LANGUAGE der Sitzung) – Deutsch oder Englisch (jede andere → Englisch).
QtObject {
    // Sofort umschalten (z. B. Sprachwahl in der Installation); leer = Systemsprache
    property string override: ""
    readonly property string lang: {
        var wanted = override ? override : (typeof gibeonLang !== "undefined" && gibeonLang) ? gibeonLang
                     : (Qt.locale().uiLanguages.length ? Qt.locale().uiLanguages[0] : Qt.locale().name)
        var code = String(wanted).substring(0, 2).toLowerCase()
        if (code === "" || code === "c" || code === "de")
            return "de"                     // auch ohne Gebietsschema (C) bleibt es Deutsch
        return Data.data[code] !== undefined ? code : "en"
    }
    // Für Datumsangaben: passendes Gebietsschema zur Sprache
    readonly property var locale: Qt.locale(lang === "en" ? "en_GB" : "de_DE")

    function tr(text) {
        if (lang === "de")
            return text
        var table = Data.data[lang]
        var hit = table ? table[text] : undefined
        return hit !== undefined && hit !== "" ? hit : text
    }
}
