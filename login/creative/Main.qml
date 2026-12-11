// Gibeon OS – Anmeldebildschirm (SDDM) im Graphit-Look.
// Sieht aus wie der Sperrbildschirm: Uhr, Benutzer, rundes Passwortfeld.
// Die Anmeldung selbst übernimmt SDDM (Objekt "sddm").
import QtQuick
import QtQuick.Controls.Basic

Item {
    id: root
    width: 1920
    height: 1080

    // Design wie zuletzt in den Einstellungen gewählt (Graphit/Porzellan + Akzent),
    // geschrieben von /usr/libexec/creative-login-look nach /var/lib/creative-os/login-look.json
    property var look: ({ design: "graphit", accent: "blau" })
    readonly property bool light: look.design === "porzellan"
    readonly property var accents: ({ "blau": ["#8fb3ff", "#3d6fe0"], "gruen": ["#6fdcc0", "#1f9e7f"],
                                      "orange": ["#ffb07a", "#d9773a"], "lila": ["#c3a6ff", "#7c4ddb"],
                                      "grau": ["#444448", "#505055"] })
    readonly property color textColor: light ? "#1c2433" : "#dce6ff"
    readonly property color muted: light ? Qt.rgba(28 / 255, 36 / 255, 51 / 255, 0.62) : Qt.rgba(220 / 255, 230 / 255, 255 / 255, 0.6)
    readonly property color accent: (accents[look.accent] || accents["blau"])[light ? 1 : 0]
    readonly property color accentText: light ? "#ffffff" : look.accent === "grau" ? "#eef1f6" : "#12151b"
    readonly property color dark: light ? "#e9eef6" : "#12151b"
    readonly property color flame: light ? "#d9773a" : "#ffb07a"
    readonly property color okColor: light ? "#1f9e7f" : "#6fdcc0"
    // Server-Modus: eigener Aufbau (Raster, Gehäuse, Kennzeichen) in den Farben von Graphit/Porzellan
    readonly property color srvAccent: !serverHealthy ? flame : accent
    readonly property color srvStatus: serverHealthy ? okColor : flame
    readonly property color srvBack: light ? "#eef2f8" : "#12151b"
    function tint(a) { return light ? Qt.rgba(20 / 255, 30 / 255, 50 / 255, a * 0.9) : Qt.rgba(1, 1, 1, a) }
    function panel(a) { return light ? Qt.rgba(1, 1, 1, Math.min(1, a + 0.04)) : Qt.rgba(28 / 255, 32 / 255, 41 / 255, a) }
    function readLook() {
        const xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== XMLHttpRequest.DONE)
                return
            try {
                if (xhr.responseText) root.look = JSON.parse(xhr.responseText)
            } catch (e) { }
        }
        xhr.open("GET", "file:///var/lib/creative-os/login-look.json")
        xhr.send()
    }
    readonly property string fontFamily: "Arial"
    // Sprache: Systemsprache (Deutsch, sonst Englisch). Eigenes kleines Wörterbuch, weil
    // der Anmeldebildschirm (SDDM) ohne das Gibeon-Modul „Creative“ (I18n) läuft.
    readonly property bool english: {
        var n = String(Qt.locale().uiLanguages.length ? Qt.locale().uiLanguages[0] : Qt.locale().name).toLowerCase()
        return n !== "" && n !== "c" && n.indexOf("de") !== 0
    }
    readonly property var dict: ({"Bitte dein Passwort eingeben.": "Please enter your password.", "Falsches Passwort. Bitte noch einmal versuchen.": "Wrong password. Please try again.", "SERVER-MODUS  ·  ": "SERVER MODE  ·  ", "ONLINE": "ONLINE", "STÖRUNG": "FAULT", "Als ": "Sign in as ", " anmelden": "", "Anmelden …": "Signing in …", "Anmelden  →": "Sign in  →", "Anmelden": "Sign in", "Passwort": "Password", "Feststelltaste ist aktiv": "Caps Lock is on", "Server läuft": "Server is running", "Server antwortet nicht": "Server is not responding", "Heimnetz": "Home network", "IP-Adresse": "IP address", "Internet": "Internet", "Läuft": "Running", "Zurück zum normalen Modus": "Back to normal mode", "Anmelden beendet den Server-Modus": "Signing in ends server mode", "Neu starten": "Restart", "Ausschalten": "Shut down", "Schau in die Kamera …": "Look at the camera …", "Gesicht nicht erkannt – bitte Passwort eingeben.": "Face not recognised – please enter your password.", "Gesichtsschlüssel: Enter drücken und in die Kamera schauen": "Face key: press Enter and look at the camera"})
    function tt(text) { return english && dict[text] !== undefined ? dict[text] : text }

    property int userIndex: Math.max(0, userModel.lastIndex)
    // Konten ohne Passwort (Systemsteuerung › Benutzerkonten) – Liste vom Konto-Helfer
    property var noPassword: []
    readonly property bool passwordless: noPassword.indexOf(userName()) >= 0
    function readNoPassword() {
        const xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== XMLHttpRequest.DONE)
                return
            root.noPassword = String(xhr.responseText || "").split("\n").map(l => l.trim()).filter(l => l.length > 0)
        }
        xhr.open("GET", "file:///var/lib/creative-os/ohne-passwort")
        xhr.send()
    }
    // Gesichtsschlüssel (Systemsteuerung › Benutzerkonten): wer ihn nutzt – Liste ohne Gesichtsdaten
    property var faces: ({})
    readonly property bool hasFace: !passwordless && !!faces[userName()] && faces[userName()].aktiv === true
    property bool faceAttempt: false          // läuft gerade ein Versuch mit der Kamera?
    property string faceTriedFor: ""           // je Konto nur ein automatischer Versuch
    function readFaces() {
        const xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== XMLHttpRequest.DONE)
                return
            try {
                const d = JSON.parse(xhr.responseText || "{}")
                root.faces = (d && typeof d === "object") ? d : {}
            } catch (e) { root.faces = {} }
            faceAuto.restart()
        }
        xhr.open("GET", "file:///var/lib/gibeon-gesichtsschluessel/uebersicht.json")
        xhr.send()
    }
    // Kurz nach dem Erscheinen bzw. Kontowechsel einmal automatisch mit dem Gesicht versuchen
    Timer {
        id: faceAuto
        interval: 700
        onTriggered: {
            if (root.hasFace && !root.serverView && !root.busy && password.text.length === 0
                    && root.faceTriedFor !== root.userName()) {
                root.faceTriedFor = root.userName()
                root.login()
            }
        }
    }
    onUserIndexChanged: faceAuto.restart()
    // Anderes Konto gewählt, während die Kamera noch für das vorige schaut: Versuch abbrechen
    // (der Gesichtsschlüssel prüft diese Datei bei jedem Kamerabild), sonst ginge das vorige
    // Konto auf, obwohl jemand anderes angemeldet werden soll.
    property bool faceCancelled: false
    function cancelFace() {
        if (!busy || !faceAttempt) return
        faceCancelled = true
        message = ""
        const xhr = new XMLHttpRequest()
        xhr.open("PUT", "file:///var/lib/sddm/gibeon-gesicht-abbruch")
        xhr.send(String(Date.now()))
    }
    function focusField() {
        if (root.passwordless) root.forceActiveFocus()
        else password.forceActiveFocus()
    }
    property string message: ""
    property bool busy: false

    // ---- Server-Modus ---------------------------------------------------------------
    // /usr/libexec/creative-servermode schreibt alle 30 s seinen Status hierher.
    // Lesen per XHR braucht QML_XHR_ALLOW_FILE_READ=1 (sddm-creative.conf).
    property var server: ({ active: false })
    property bool loginRequested: false        // „Zurück zum normalen Modus“ gedrückt
    property bool dimmed: false                 // Bildschirm abgedunkelt (spart Strom/Display)
    readonly property bool serverView: server.active === true && !loginRequested
    readonly property bool serverHealthy: server.server === true
                                          && (Date.now() / 1000 - (server.updated || 0)) < 120

    function readServer() {
        const xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== XMLHttpRequest.DONE)
                return
            try {
                root.server = xhr.responseText ? JSON.parse(xhr.responseText) : { active: false }
            } catch (e) {
                root.server = { active: false }
            }
        }
        xhr.open("GET", "file:///var/lib/creative-servermode/state.json")
        xhr.send()
    }
    function wake() {
        root.dimmed = false
        idle.restart()
        if (root.loginRequested)
            backToMask.restart()
    }
    function sinceText() {
        if (!server.since)
            return ""
        const d = new Date(server.since * 1000)
        const today = new Date()
        const sameDay = d.toDateString() === today.toDateString()
        if (root.english)
            return "since " + (sameDay ? "" : Qt.formatDate(d, "d MMM ")) + Qt.formatTime(d, "HH:mm")
        return "seit " + (sameDay ? "" : Qt.formatDate(d, "dd.MM. ")) + Qt.formatTime(d, "HH:mm") + " Uhr"
    }

    Timer { interval: 5000; running: true; repeat: true; triggeredOnStart: true; onTriggered: root.readServer() }
    // Nach 2 Minuten ohne Eingabe im Server-Modus abdunkeln
    Timer { id: idle; interval: 120000; running: root.server.active === true; onTriggered: root.dimmed = true }
    // Anmeldung angefangen, aber liegen gelassen → nach 1 Minute zurück zur Maske
    Timer {
        id: backToMask
        interval: 60000
        onTriggered: { root.loginRequested = false; password.text = ""; root.message = "" }
    }

    function userName() {
        const i = userModel.index(root.userIndex, 0)
        return userModel.data(i, Qt.UserRole + 1) || ""          // name
    }
    function realName() {
        const i = userModel.index(root.userIndex, 0)
        return userModel.data(i, Qt.UserRole + 2) || userName()   // realName
    }
    function userIcon() {
        // Profilbild vom Kontodienst (AccountsService); SDDMs Standard-Gesicht zählt nicht
        const i = userModel.index(root.userIndex, 0)
        const icon = String(userModel.data(i, Qt.UserRole + 4) || "")   // icon
        if (!icon.length || icon.indexOf("/sddm/faces/") >= 0 || icon.indexOf("default") >= 0)
            return ""
        return icon.indexOf("file:") === 0 ? icon : "file://" + icon
    }
    function initials() {
        const words = String(realName()).replace(/-/g, " ").split(/\s+/).filter(w => w.length > 0)
        if (words.length >= 2)
            return (words[0].charAt(0) + words[words.length - 1].charAt(0)).toUpperCase()
        return words.length ? words[0].charAt(0).toUpperCase() : "?"
    }
    function sessionIndex() {
        // Nur die Gibeon-Sitzung anbieten, sonst die zuletzt benutzte
        for (let n = 0; n < sessionModel.rowCount(); n++) {
            const name = sessionModel.data(sessionModel.index(n, 0), Qt.UserRole + 4) || ""   // name
            const file = sessionModel.data(sessionModel.index(n, 0), Qt.UserRole + 2) || ""   // file
            if (String(file).indexOf("creative") >= 0 || String(name).indexOf("Creative") >= 0)
                return n
        }
        return sessionModel.lastIndex
    }
    property bool triedEmpty: false
    function login() {
        if (busy)
            return
        // Leeres Feld: Konten ohne Passwort melden sich so an (Enter oder Pfeil)
        triedEmpty = password.text.length === 0 && !passwordless
        faceAttempt = triedEmpty && hasFace
        busy = true
        message = faceAttempt ? tt("Schau in die Kamera …") : ""
        sddm.login(userName(), passwordless ? "" : password.text, sessionIndex())
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.busy = false
            if (root.faceCancelled) {
                // abgebrochen wegen Kontowechsel: still zurück, für das neue Konto neu versuchen
                root.faceCancelled = false
                root.faceAttempt = false
                root.message = ""
                root.focusField()
                faceAuto.restart()
                return
            }
            if (root.passwordless) {
                // Konto hat doch ein Passwort bekommen: Feld wieder zeigen
                root.message = root.tt("Bitte dein Passwort eingeben.")
                root.noPassword = root.noPassword.filter(n => n !== root.userName())
                password.forceActiveFocus()
                return
            }
            if (root.faceAttempt) {
                root.faceAttempt = false
                root.message = root.tt("Gesicht nicht erkannt – bitte Passwort eingeben.")
                password.text = ""
                password.forceActiveFocus()
                return
            }
            root.message = root.tt(root.triedEmpty ? "Bitte dein Passwort eingeben." : "Falsches Passwort. Bitte noch einmal versuchen.")
            password.text = ""
            password.forceActiveFocus()
            if (!root.triedEmpty) shake.restart()
        }
        function onLoginSucceeded() {
            root.message = ""
        }
    }

    // ---- Hintergrund ----------------------------------------------------------------
    // Welle wie auf dem Schreibtisch: Grund in der Akzentfarbe, Lichtbänder bewegt (WelleLive.qml).
    // Klappt das Bewegte nicht, bleibt das Standbild.
    property var welleData: ({})
    function readWelle() {
        const xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== XMLHttpRequest.DONE)
                return
            try {
                if (xhr.responseText) root.welleData = JSON.parse(xhr.responseText)
            } catch (e) { }
        }
        xhr.open("GET", Qt.resolvedUrl("welle.json"))
        xhr.send()
    }
    readonly property string welleAccent: ["blau", "gruen", "orange", "lila", "grau"].indexOf(look.accent) >= 0 ? look.accent : "blau"
    readonly property bool welleLive: welleLoader.status === Loader.Ready && !!welleData.graphit
    Rectangle { anchors.fill: parent; color: root.dark }
    Image {
        anchors.fill: parent
        visible: !root.welleLive
        source: Qt.resolvedUrl(root.light ? "background-light.svg" : (config.background || "background.svg"))
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: width
        sourceSize.height: height
        asynchronous: true
    }
    Image {
        anchors.fill: parent
        visible: root.welleLive
        source: Qt.resolvedUrl("welle/" + (root.light ? "porzellan" : "graphit") + "/"
                               + (root.welleAccent === "blau" ? "grund.svg" : "grund-" + root.welleAccent + ".svg"))
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: width
        sourceSize.height: height
        asynchronous: true
    }
    Loader {
        id: welleLoader
        anchors.fill: parent
        source: "WelleLive.qml"
        visible: root.welleLive && !root.serverView
        onLoaded: {
            item.d = Qt.binding(() => root.welleData[root.light ? "porzellan" : "graphit"] || ({}))
            item.accent = Qt.binding(() => root.welleAccent)
        }
    }
    Rectangle { anchors.fill: parent; color: root.light ? Qt.rgba(0.93, 0.95, 0.98, 0.25) : Qt.rgba(0.05, 0.06, 0.08, 0.38) }

    // ---- Server-Modus: eigene Szene (einfarbig, Server-Gehäuse, Kennzeichen) --------
    Item {
        id: serverScene
        anchors.fill: parent
        opacity: root.serverView ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 500 } }

        // Einfarbiger Hintergrund
        Rectangle { anchors.fill: parent; color: root.srvBack }

        // Kennzeichen oben links
        Rectangle {
            x: 28; y: 26
            width: badgeRow.implicitWidth + 30
            height: 38
            radius: 19
            color: root.panel(0.9)
            border.color: root.tint(0.10)
            Row {
                id: badgeRow
                anchors.centerIn: parent
                spacing: 10
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 9; height: 9; radius: 5
                    color: root.srvStatus
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.tt("SERVER-MODUS  ·  ") + (root.serverHealthy ? "ONLINE" : root.tt("STÖRUNG"))
                    color: root.textColor
                    font.family: root.fontFamily
                    font.pixelSize: 13
                    font.bold: true
                    font.letterSpacing: 2
                }
            }
        }
        // Uhr klein oben rechts
        Column {
            anchors.right: parent.right
            anchors.rightMargin: 32
            y: 22
            spacing: 2
            Text { id: srvClock; anchors.right: parent.right; color: root.textColor; font.family: root.fontFamily; font.pixelSize: 34; font.bold: true }
            Text { id: srvDate; anchors.right: parent.right; color: root.muted; font.family: root.fontFamily; font.pixelSize: 14 }
        }

        // Server-Gehäuse mit blinkenden LEDs im drehenden Ring
        Item {
            id: rack
            width: 220; height: 220
            anchors.horizontalCenter: parent.horizontalCenter
            y: parent.height * 0.13
            Rectangle {
                anchors.fill: parent
                radius: width / 2
                color: root.panel(root.light ? 0.7 : 0.6)
                border.color: root.tint(0.10)
                border.width: 1
            }
            Canvas {
                id: arc
                anchors.fill: parent
                property color c: root.srvAccent
                onCChanged: requestPaint()
                onPaint: {
                    const g = getContext("2d")
                    g.reset()
                    g.strokeStyle = c
                    g.lineWidth = 3
                    g.lineCap = "round"
                    g.beginPath(); g.arc(width / 2, height / 2, width / 2 - 3, -0.5, 0.9); g.stroke()
                    g.globalAlpha = 0.5
                    g.beginPath(); g.arc(width / 2, height / 2, width / 2 - 3, 2.6, 3.3); g.stroke()
                }
                RotationAnimator on rotation {
                    running: root.serverView && !root.dimmed
                    from: 0; to: 360
                    duration: 9000
                    loops: Animation.Infinite
                }
            }
            Column {
                anchors.centerIn: parent
                spacing: 7
                Repeater {
                    model: 3
                    delegate: Rectangle {
                        id: unit
                        required property int index
                        width: 112; height: 26; radius: 6
                        color: root.light ? "#ffffff" : "#232936"
                        border.color: root.tint(0.14)
                        Row {
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 6
                            Repeater {
                                model: 2
                                delegate: Rectangle {
                                    id: led
                                    required property int index
                                    width: 7; height: 7; radius: 4
                                    color: led.index === 0 ? root.srvStatus : root.accent
                                    SequentialAnimation on opacity {
                                        running: root.serverView && root.serverHealthy && !root.dimmed
                                        loops: Animation.Infinite
                                        PauseAnimation { duration: 180 * (unit.index * 2 + led.index + 1) }
                                        NumberAnimation { to: 0.2; duration: 90 }
                                        NumberAnimation { to: 1; duration: 90 }
                                        PauseAnimation { duration: 700 + 260 * unit.index }
                                    }
                                }
                            }
                        }
                        Column {
                            anchors.right: parent.right
                            anchors.rightMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 3
                            Repeater {
                                model: 3
                                delegate: Rectangle { width: 34; height: 2; radius: 1; color: root.tint(0.18) }
                            }
                        }
                    }
                }
            }
        }
    }

    // ---- Uhr ------------------------------------------------------------------------
    Column {
        visible: !root.serverView
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height * 0.14
        spacing: 6
        Text {
            id: clock
            anchors.horizontalCenter: parent.horizontalCenter
            color: root.textColor
            font.family: root.fontFamily
            font.pixelSize: 96
            font.bold: true
        }
        Text {
            id: date
            anchors.horizontalCenter: parent.horizontalCenter
            color: root.textColor
            font.family: root.fontFamily
            font.pixelSize: 20
        }
    }
    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            const now = new Date()
            clock.text = Qt.formatTime(now, "HH:mm")
            srvClock.text = clock.text
            const days = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"]
            const months = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
                            "September", "Oktober", "November", "Dezember"]
            date.text = root.english ? Qt.locale("en_GB").toString(now, "dddd, d MMMM")
                                     : days[now.getDay()] + ", " + now.getDate() + ". " + months[now.getMonth()]
            srvDate.text = date.text
        }
    }

    // ---- Benutzer + Passwort --------------------------------------------------------
    Column {
        id: loginBox
        visible: !root.serverView
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height * 0.48
        spacing: 16

        Rectangle {
            id: avatar
            anchors.horizontalCenter: parent.horizontalCenter
            width: 96; height: 96; radius: 48
            color: face.status === Image.Ready ? "transparent" : root.accent
            scale: root.passwordless && avatarMouse.containsMouse ? 1.06 : 1
            Behavior on scale { NumberAnimation { duration: 120 } }
            // Ring zeigt: hier klicken zum Anmelden
            Rectangle {
                anchors.fill: parent
                anchors.margins: -5
                radius: width / 2
                color: "transparent"
                border.color: root.accent
                border.width: 2
                visible: root.passwordless
                opacity: avatarMouse.containsMouse ? 1 : 0.55
            }
            MouseArea {
                id: avatarMouse
                anchors.fill: parent
                anchors.margins: -5
                enabled: root.passwordless
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.login()
            }
            Accessible.role: root.passwordless ? Accessible.Button : Accessible.Graphic
            Accessible.name: root.passwordless ? root.tt("Als ") + root.realName() + root.tt(" anmelden") : root.realName()
            Text {
                anchors.centerIn: parent
                visible: face.status !== Image.Ready
                text: root.initials()
                color: root.accentText
                font.family: root.fontFamily
                font.pixelSize: text.length > 1 ? 36 : 40
                font.bold: true
            }
            // Profilbild (schon rund gespeichert); fehlt es, bleibt das Kürzel
            Image {
                id: face
                anchors.fill: parent
                source: root.userIcon()
                visible: status === Image.Ready
                fillMode: Image.PreserveAspectCrop
                sourceSize.width: 192
                sourceSize.height: 192
                smooth: true
                cache: false
            }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.realName()
            color: root.textColor
            font.family: root.fontFamily
            font.pixelSize: 22
            font.bold: true
        }

        Rectangle {
            id: signIn
            visible: root.passwordless
            anchors.horizontalCenter: parent.horizontalCenter
            width: 200; height: 50; radius: 25
            color: signInMouse.pressed ? Qt.darker(root.accent, 1.15) : root.accent
            opacity: signInMouse.containsMouse ? 1 : 0.92
            Text {
                anchors.centerIn: parent
                text: root.tt(root.busy ? "Anmelden …" : "Anmelden  →")
                color: root.accentText
                font.family: root.fontFamily
                font.pixelSize: 16
                font.bold: true
            }
            MouseArea { id: signInMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.login() }
            Accessible.role: Accessible.Button
            Accessible.name: root.tt("Anmelden")
            Accessible.onPressAction: root.login()
        }
        Item {
            id: field
            visible: !root.passwordless
            anchors.horizontalCenter: parent.horizontalCenter
            width: 340
            height: 50
            Rectangle {
                anchors.fill: parent
                radius: 25
                color: root.panel(0.92)
                border.color: password.activeFocus ? root.accent : root.tint(0.12)
                border.width: password.activeFocus ? 2 : 1
            }
            TextField {
                id: password
                anchors.fill: parent
                anchors.rightMargin: 50
                leftPadding: 22
                echoMode: TextInput.Password
                placeholderText: root.tt("Passwort")
                placeholderTextColor: root.muted
                color: root.textColor
                font.family: root.fontFamily
                font.pixelSize: 16
                background: null
                focus: true
                enabled: !root.busy
                onAccepted: root.login()
                onTextChanged: root.wake()
                Keys.onEscapePressed: text = ""
            }
            Rectangle {
                anchors.right: parent.right
                anchors.rightMargin: 6
                anchors.verticalCenter: parent.verticalCenter
                width: 38; height: 38; radius: 19
                color: goMouse.pressed ? Qt.darker(root.accent, 1.15) : root.accent
                opacity: password.text.length ? 1 : 0.75
                Text {
                    anchors.centerIn: parent
                    text: root.busy ? "…" : "→"
                    color: root.accentText
                    font.pixelSize: 20
                    font.bold: true
                }
                MouseArea { id: goMouse; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.login() }
            }
            SequentialAnimation {
                id: shake
                NumberAnimation { target: field; property: "anchors.horizontalCenterOffset"; to: -12; duration: 50 }
                NumberAnimation { target: field; property: "anchors.horizontalCenterOffset"; to: 12; duration: 70 }
                NumberAnimation { target: field; property: "anchors.horizontalCenterOffset"; to: -8; duration: 60 }
                NumberAnimation { target: field; property: "anchors.horizontalCenterOffset"; to: 0; duration: 50 }
            }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.message || (keyboard && keyboard.capsLock ? root.tt("Feststelltaste ist aktiv")
                                    : root.hasFace ? root.tt("Gesichtsschlüssel: Enter drücken und in die Kamera schauen") : " ")
            color: root.faceAttempt ? root.textColor
                   : (!root.message && !(keyboard && keyboard.capsLock)) ? root.muted : root.flame
            font.family: root.fontFamily
            font.pixelSize: 14
        }
    }

    // ---- Server-Modus: Maske statt Anmeldung -------------------------------------------
    Rectangle {
        id: serverCard
        visible: root.serverView
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height * 0.13 + 250
        width: 540
        height: serverColumn.implicitHeight + 64
        radius: 22
        color: root.panel(0.92)
        border.color: root.tint(0.08)

        Column {
            id: serverColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 32
            spacing: 14

            Row {
                spacing: 12
                Rectangle {
                    id: statusDot
                    anchors.verticalCenter: parent.verticalCenter
                    width: 12; height: 12; radius: 6
                    color: root.srvStatus
                    SequentialAnimation on opacity {
                        running: root.serverView && root.serverHealthy
                        loops: Animation.Infinite
                        NumberAnimation { to: 0.35; duration: 1400; easing.type: Easing.InOutSine }
                        NumberAnimation { to: 1; duration: 1400; easing.type: Easing.InOutSine }
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.tt(root.serverHealthy ? "Server läuft" : "Server antwortet nicht")
                    color: root.textColor
                    font.family: root.fontFamily
                    font.pixelSize: 26
                    font.bold: true
                }
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: root.serverHealthy
                      ? "„Mein Server“ ist online. Alles andere ruht, der PC geht nicht in Bereitschaft."
                      : "„Mein Server“ antwortet gerade nicht. Melde dich an und prüfe ihn in der Systemsteuerung."
                color: root.serverHealthy ? root.muted : root.flame
                font.family: root.fontFamily
                font.pixelSize: 15
                lineHeight: 1.3
            }

            Rectangle { width: parent.width; height: 1; color: root.tint(0.08) }

            // Adressen
            Repeater {
                model: [
                    root.server.host ? { k: root.tt("Heimnetz"), v: "http://" + root.server.host + ".local" } : null,
                    (root.server.ips || []).length ? { k: root.tt("IP-Adresse"), v: root.server.ips.join(", ") } : null,
                    root.server.domain ? { k: "Internet", v: "https://" + root.server.domain } : null,
                    root.server.since ? { k: root.tt("Läuft"), v: root.sinceText() } : null
                ].filter(x => x !== null)
                delegate: Row {
                    required property var modelData
                    spacing: 12
                    Text {
                        width: 110
                        text: parent.modelData.k
                        color: root.muted
                        font.family: root.fontFamily
                        font.pixelSize: 14
                    }
                    Text {
                        text: parent.modelData.v
                        color: root.textColor
                        font.pixelSize: 14
                        font.bold: true
                        font.family: "monospace"
                    }
                }
            }

            Item { width: 1; height: 6 }

            // Zurück zum normalen Modus → Passwortfeld
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: backLabel.implicitWidth + 48
                height: 46
                radius: 23
                color: backMouse.pressed ? Qt.darker(root.srvAccent, 1.15) : root.srvAccent
                Text {
                    id: backLabel
                    anchors.centerIn: parent
                    text: root.tt("Zurück zum normalen Modus")
                    color: root.accentText
                    font.family: root.fontFamily
                    font.pixelSize: 15
                    font.bold: true
                }
                MouseArea {
                    id: backMouse
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        root.loginRequested = true
                        root.message = ""
                        backToMask.restart()
                        password.forceActiveFocus()
                    }
                }
                Accessible.role: Accessible.Button
                Accessible.name: backLabel.text
            }
        }
    }

    // Hinweis über dem Passwortfeld, wenn man aus der Maske kommt
    Column {
        visible: root.server.active === true && root.loginRequested
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: loginBox.top
        anchors.bottomMargin: 18
        spacing: 6
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.tt("Anmelden beendet den Server-Modus")
            color: root.muted
            font.family: root.fontFamily
            font.pixelSize: 14
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "‹ Zurück zur Server-Ansicht"
            color: root.accent
            font.family: root.fontFamily
            font.pixelSize: 14
            MouseArea {
                anchors.fill: parent
                anchors.margins: -6
                cursorShape: Qt.PointingHandCursor
                onClicked: { root.loginRequested = false; password.text = ""; root.message = "" }
            }
        }
    }

    // ---- Andere Benutzer ---------------------------------------------------------------
    Row {
        visible: userModel.count > 1 && !root.serverView
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 40
        spacing: 14
        Repeater {
            model: userModel
            delegate: Rectangle {
                width: 150; height: 44; radius: 22
                color: index === root.userIndex ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
                                                : (um.containsMouse ? root.tint(0.1) : root.panel(0.8))
                border.color: index === root.userIndex ? root.accent : root.tint(0.1)
                Text {
                    anchors.centerIn: parent
                    text: model.realName || model.name
                    color: root.textColor
                    font.family: root.fontFamily
                    font.pixelSize: 14
                    font.bold: index === root.userIndex
                }
                MouseArea {
                    id: um
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: { if (index !== root.userIndex) root.cancelFace(); root.userIndex = index; password.text = ""; root.message = ""; root.focusField() }
                }
            }
        }
    }

    // ---- Neustart / Ausschalten --------------------------------------------------------
    Row {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 28
        spacing: 10
        PowerButton { visible: sddm.canReboot; label: root.tt("Neu starten"); glyph: "↻"; onActivated: sddm.reboot() }
        PowerButton { visible: sddm.canPowerOff; label: root.tt("Ausschalten"); glyph: "⏻"; onActivated: sddm.powerOff() }
    }

    component PowerButton: Rectangle {
        id: pb
        property string label
        property string glyph
        signal activated()
        width: row.implicitWidth + 28
        height: 44
        radius: 22
        color: pm.containsMouse ? root.tint(0.12) : root.panel(0.8)
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            Text { text: pb.glyph; color: root.textColor; font.pixelSize: 17; anchors.verticalCenter: parent.verticalCenter }
            Text { text: pb.label; color: root.textColor; font.family: root.fontFamily; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter }
        }
        MouseArea { id: pm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pb.activated() }
    }

    // ---- Abdunkeln im Server-Modus; jede Maus-/Tastatureingabe weckt auf -------------
    HoverHandler { onPointChanged: if (root.server.active === true) root.wake() }
    Rectangle {
        anchors.fill: parent
        z: 60
        color: "black"
        opacity: root.dimmed ? 0.92 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 800 } }
        MouseArea { anchors.fill: parent; onClicked: root.wake() }
    }
    Keys.onPressed: (event) => {
        root.wake()
        // Ohne Passwort: Enter meldet direkt an
        if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && root.passwordless && !root.serverView)
            root.login()
    }
    onLoginRequestedChanged: if (!loginRequested) backToMask.stop()
    onServerViewChanged: serverView ? root.forceActiveFocus() : root.focusField()
    onPasswordlessChanged: if (!serverView) root.focusField()

    Component.onCompleted: { readLook(); readWelle(); readNoPassword(); readFaces(); root.focusField() }
}
