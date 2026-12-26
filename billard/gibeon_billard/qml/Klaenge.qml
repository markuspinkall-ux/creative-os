import QtQuick
import QtMultimedia

// Spielt die Geräusche ab, die die Physik in st.klaenge gesammelt hat (Art + Stärke 0…1)
Item {
    id: k
    property bool an: true
    property var arten: []
    property var _pools: ({})
    property var _zuletzt: ({})

    Component { id: effekt; SoundEffect { } }

    Component.onCompleted: {
        var p = {}
        for (var i = 0; i < arten.length; i++) {
            var liste = []
            for (var j = 0; j < 3; j++)          // drei pro Art: schnelle Treffer hintereinander überlappen
                liste.push(effekt.createObject(k, { source: Qt.resolvedUrl("klang/" + arten[i] + ".wav") }))
            p[arten[i]] = { liste: liste, n: 0 }
        }
        _pools = p
    }

    function abspielen(st) {
        if (!st || !st.klaenge || st.klaenge.length === 0) return
        var neu = st.klaenge
        st.klaenge = []
        if (!an) return
        var jetzt = Date.now()
        for (var i = 0; i < neu.length; i++) {
            var e = neu[i], p = _pools[e.art]
            if (!p || jetzt - (_zuletzt[e.art] || 0) < 35) continue
            _zuletzt[e.art] = jetzt
            var s = p.liste[p.n]
            p.n = (p.n + 1) % p.liste.length
            s.volume = 0.12 + 0.88 * e.staerke
            s.play()
        }
    }
}
