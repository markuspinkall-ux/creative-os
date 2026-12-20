import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Dateien – der Dateimanager von Gibeon OS.
ApplicationWindow {
    id: win

    width: 1280
    height: 780
    minimumWidth: 820
    minimumHeight: 520
    visible: true
    color: Theme.surface
    title: (fm.page === "pc" ? I18n.tr("Dieser PC") : fm.page === "trash" ? I18n.tr("Papierkorb") : fm.crumbs[fm.crumbs.length - 1].name) + I18n.tr(" – Dateien")
    font.family: Theme.fontFamily

    readonly property bool inFolder: fm.page === "folder"
    readonly property bool inTrash: fm.page === "trash"
    readonly property bool hasSel: fm.selectedCount > 0
    // Solange ein Dialog offen ist, gelten die Tastenkürzel nicht
    readonly property bool free: !nameDialog.opened && !confirmDialog.opened && !propsDialog.opened && !openWithDialog.opened

    // ---- Aktionen --------------------------------------------------------------
    function newFolder() {
        if (inFolder)
            nameDialog.ask(I18n.tr("Neuer Ordner"), I18n.tr("Anlegen"), I18n.tr("Neuer Ordner"), (n) => fm.newFolder(n))
    }
    function newTextFile() {
        if (inFolder)
            nameDialog.ask(I18n.tr("Neues Textdokument"), I18n.tr("Anlegen"), I18n.tr("Neues Dokument.txt"), (n) => fm.newTextFile(n))
    }
    function rename() {
        if (inFolder && fm.selectedCount === 1)
            nameDialog.ask(I18n.tr("Umbenennen"), I18n.tr("Umbenennen"), fm.selectedName, (n) => fm.renameSelected(n))
    }
    function openWith() {
        const paths = fm.selectedFilePaths()
        if (paths.length) {
            openWithPanel.load(paths)
            openWithDialog.open()
        }
    }
    function properties() {
        if (hasSel) {
            fm.requestProperties()
            propsDialog.open()
        }
    }
    function emptyTrash() {
        confirmDialog.open()
    }
    // Löschen: normal in den Papierkorb. Auf Server-Freigaben (z. B. „www“) gibt es keinen –
    // dann nach Rückfrage endgültig löschen (vorher schlug das Löschen dort einfach fehl).
    function loeschen() {
        if (fm.selectionWithoutTrash()) deleteDialog.open()
        else fm.trashSelection()
    }

    Connections {
        target: fm
        function onPropertiesReady(info) { propsDialog.info = info }
        function onServerLinkRequested(felder) { serverDialog.ask(felder) }
        function onLocationChanged() { search.text = "" }
    }

    // ---- Tastenkürzel (wie bei Windows) ------------------------------------------
    Shortcut { sequences: ["Ctrl+C"]; enabled: win.free && (inFolder && hasSel); onActivated: fm.copySelection() }
    Shortcut { sequences: ["Ctrl+X"]; enabled: win.free && (inFolder && hasSel); onActivated: fm.cutSelection() }
    Shortcut { sequences: ["Ctrl+V"]; enabled: win.free && (fm.canPaste); onActivated: fm.paste() }
    Shortcut { sequences: ["Ctrl+Z"]; enabled: win.free; onActivated: fm.undo() }
    Shortcut { sequences: ["Ctrl+A"]; enabled: win.free; onActivated: fm.selectAll() }
    Shortcut { sequences: ["F2"]; enabled: win.free; onActivated: win.rename() }
    Shortcut { sequences: ["Delete"]; enabled: win.free && (inFolder && hasSel); onActivated: win.loeschen() }
    Shortcut { sequences: ["Return", "Enter"]; enabled: win.free && (hasSel && !search.activeFocus); onActivated: inTrash ? fm.restoreSelection() : fm.openSelection() }
    Shortcut { sequences: ["Alt+Return"]; enabled: win.free; onActivated: win.properties() }
    Shortcut { sequences: ["Ctrl+Shift+N"]; enabled: win.free; onActivated: win.newFolder() }
    Shortcut { sequences: ["Alt+Left", "Back"]; enabled: win.free; onActivated: fm.back() }
    Shortcut { sequences: ["Alt+Right", I18n.tr("Forward")]; enabled: win.free; onActivated: fm.forward() }
    Shortcut { sequences: ["Alt+Up", "Backspace"]; enabled: win.free && (!search.activeFocus); onActivated: fm.up() }
    Shortcut { sequences: ["F5", "Ctrl+R"]; enabled: win.free; onActivated: fm.refresh() }
    Shortcut { sequences: ["Ctrl+F"]; enabled: win.free; onActivated: search.forceActiveFocus() }
    Shortcut { sequences: ["Ctrl+L"]; enabled: win.free; onActivated: search.forceActiveFocus() }
    Shortcut { sequences: ["Escape"]; enabled: win.free; onActivated: { if (search.text.length) search.text = ""; else fm.clearSelection() } }
    Shortcut { sequences: ["Ctrl+W", "Ctrl+Q"]; enabled: win.free; onActivated: win.close() }

    // ---- Kopfzeile: Navigation, Pfad, Suche ----------------------------------------
    header: Column {
        Rectangle {
            width: win.width
            height: 50
            color: Theme.raised

            Row {
                id: nav
                x: 10
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                CToolButton { icon: "back"; tip: I18n.tr("Zurück (Alt+←)"); enabled: fm.canBack; onClicked: fm.back() }
                CToolButton { icon: "forward"; tip: "Vor (Alt+→)"; enabled: fm.canForward; onClicked: fm.forward() }
                CToolButton { icon: "up"; tip: I18n.tr("Übergeordneter Ordner"); enabled: fm.canUp; onClicked: fm.up() }
            }

            // Pfad als anklickbare Stationen
            Rectangle {
                id: crumbBox
                anchors.left: nav.right
                anchors.leftMargin: 10
                anchors.right: searchBox.left
                anchors.rightMargin: 10
                anchors.verticalCenter: parent.verticalCenter
                height: 34
                radius: 10
                color: Theme.ground
                clip: true

                Row {
                    id: crumbRow
                    x: Math.min(14, crumbBox.width - width - 14)
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 4
                    SvgIcon {
                        name: inTrash ? "trash" : (fm.page === "pc" ? "pc" : "files")
                        size: 15
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    Item { width: 4; height: 1 }
                    Repeater {
                        model: fm.crumbs
                        delegate: Row {
                            spacing: 4
                            anchors.verticalCenter: parent.verticalCenter
                            Text {
                                visible: index > 0
                                text: "›"
                                color: Theme.textMuted
                                font.pixelSize: 13
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            Rectangle {
                                readonly property bool last: index === fm.crumbs.length - 1
                                width: ct.implicitWidth + 12
                                height: 26
                                radius: 7
                                color: cm.containsMouse && !last ? Theme.hover : "transparent"
                                Text {
                                    id: ct
                                    anchors.centerIn: parent
                                    text: modelData.name
                                    color: Theme.text
                                    font.pixelSize: 13
                                    font.bold: parent.last
                                }
                                MouseArea {
                                    id: cm
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: modelData.path.length ? fm.navigate(modelData.path) : fm.openPage(index === 0 && fm.page === "folder" ? "pc" : fm.page)
                                }
                            }
                        }
                    }
                }
            }

            Rectangle {
                id: searchBox
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(280, win.width * 0.24)
                height: 34
                radius: 10
                color: Theme.ground
                border.color: search.activeFocus ? Theme.accent : "transparent"
                visible: fm.page !== "pc"

                SvgIcon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 14 }
                TextField {
                    GibeonT.ContextMenu.menu: CTextMenu {}
                    id: search
                    anchors.fill: parent
                    leftPadding: 34
                    rightPadding: 10
                    color: Theme.text
                    placeholderText: inTrash ? I18n.tr("Papierkorb durchsuchen") : (fm.crumbs[fm.crumbs.length - 1].name + I18n.tr(" durchsuchen"))
                    placeholderTextColor: Theme.textMuted
                    selectionColor: Theme.accent
                    selectedTextColor: Theme.accentText
                    font.pixelSize: 13
                    background: null
                    onTextChanged: fm.setFilter(text)
                    Keys.onEscapePressed: { text = ""; focus = false }
                }
            }
        }

        // ---- Werkzeugleiste --------------------------------------------------------
        Rectangle {
            width: win.width
            height: 48
            color: Theme.surface
            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: Theme.tint(0.05) }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.tint(0.05) }

            Row {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                visible: !inTrash

                CToolButton {
                    id: newBtn
                    icon: "plus-dark"
                    text: I18n.tr("Neu")
                    primary: true
                    enabled: inFolder
                    onClicked: newMenu.openAt(newBtn, 0, newBtn.height + 6)
                }
                Rectangle { width: 1; height: 22; color: Theme.tint(0.1); anchors.verticalCenter: parent.verticalCenter }
                Item { width: 4; height: 1 }
                CToolButton { icon: "cut"; text: I18n.tr("Ausschneiden"); enabled: inFolder && hasSel; onClicked: fm.cutSelection() }
                CToolButton { icon: "copy"; text: I18n.tr("Kopieren"); enabled: inFolder && hasSel; onClicked: fm.copySelection() }
                CToolButton { icon: "paste"; text: I18n.tr("Einfügen"); enabled: fm.canPaste && !fm.busy; onClicked: fm.paste() }
                CToolButton { icon: "rename"; text: I18n.tr("Umbenennen"); enabled: inFolder && fm.selectedCount === 1; onClicked: win.rename() }
                CToolButton { icon: "trash"; text: I18n.tr("Löschen"); enabled: inFolder && hasSel; onClicked: win.loeschen() }
            }

            Row {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                visible: inTrash
                CToolButton { icon: "restore"; text: I18n.tr("Wiederherstellen"); enabled: hasSel; onClicked: fm.restoreSelection() }
                CToolButton { icon: "trash"; text: I18n.tr("Papierkorb leeren"); onClicked: win.emptyTrash() }
            }

            CToolButton {
                id: viewBtn
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                visible: fm.page !== "pc"
                icon: fm.view === "list" ? "grid" : "list"
                text: fm.view === "list" ? I18n.tr("Kacheln") : I18n.tr("Liste")
                color: Theme.tint(0.06)
                onClicked: fm.view = (fm.view === "list" ? "tiles" : "list")
            }
        }
    }

    // ---- Inhalt -----------------------------------------------------------------
    Sidebar {
        id: sidebar
        width: 230
        anchors.top: parent.top
        anchors.bottom: status.top
        anchors.left: parent.left
        onAddServerRequested: serverDialog.ask({})
        onServerMenuRequested: (drive, index, src, mx, my) => win.openServerMenu(drive, index, src, mx, my)
    }

    Item {
        id: content
        anchors.left: sidebar.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: status.top

        PcView {
            anchors.fill: parent
            visible: fm.page === "pc"
            onAddServerRequested: serverDialog.ask({})
            onServerMenuRequested: (drive, index, src, mx, my) => win.openServerMenu(drive, index, src, mx, my)
        }

        FolderView {
            id: folder
            anchors.fill: parent
            visible: fm.page !== "pc"
            searchActive: search.text.length > 0
            onItemMenu: (src, x, y) => {
                itemMenu.items = inTrash ? win.trashItemMenu() : win.fileItemMenu()
                itemMenu.openAt(src, x, y)
            }
            onBackgroundMenu: (src, x, y) => {
                if (inTrash) return
                bgMenu.openAt(src, x, y)
            }
        }

        // Rückmeldung „… wurde in den Papierkorb verschoben  [Rückgängig]“
        Rectangle {
            id: toast
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: fm.toast.length ? 18 : -60
            visible: opacity > 0
            opacity: fm.toast.length ? 1 : 0
            width: Math.min(parent.width - 40, toastRow.implicitWidth + 28)
            height: 50
            radius: 12
            color: Theme.raised
            border.color: Theme.hairline
            Behavior on anchors.bottomMargin { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            Behavior on opacity { NumberAnimation { duration: 180 } }

            Row {
                id: toastRow
                anchors.centerIn: parent
                spacing: 16
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: fm.toast
                    color: Theme.text
                    font.pixelSize: 13
                    width: Math.min(implicitWidth, content.width - 200)
                    elide: Text.ElideMiddle
                }
                CButton {
                    visible: fm.toastCanUndo
                    text: I18n.tr("Rückgängig")
                    primary: true
                    implicitHeight: 30
                    anchors.verticalCenter: parent.verticalCenter
                    onClicked: fm.undo()
                }
            }
        }

        // Laufende Kopie
        Rectangle {
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 14
            visible: fm.busy
            width: busyRow.implicitWidth + 24
            height: 36
            radius: 10
            color: Theme.raised
            border.color: Theme.hairline
            Row {
                id: busyRow
                anchors.centerIn: parent
                spacing: 10
                BusyIndicator {
                    width: 18; height: 18
                    running: fm.busy
                    anchors.verticalCenter: parent.verticalCenter
                    contentItem: Item {
                        RotationAnimator on rotation { from: 0; to: 360; duration: 900; loops: Animation.Infinite; running: fm.busy }
                        Rectangle {
                            anchors.fill: parent
                            radius: width / 2
                            color: "transparent"
                            border.width: 2
                            border.color: Theme.accent
                            Rectangle { width: 6; height: 6; radius: 3; color: Theme.raised; x: parent.width / 2 - 3; y: -2 }
                        }
                    }
                }
                Text { text: fm.busyText; color: Theme.text; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
            }
        }
    }

    // ---- Statuszeile ------------------------------------------------------------
    Rectangle {
        id: status
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 30
        color: Theme.surface
        Rectangle { width: parent.width; height: 1; color: Theme.tint(0.05) }
        Text {
            x: 16
            anchors.verticalCenter: parent.verticalCenter
            text: fm.page === "pc" ? (fm.drives.length + (fm.drives.length === 1 ? I18n.tr(" Laufwerk") : I18n.tr(" Laufwerke"))) : fm.status
            color: Theme.text
            font.pixelSize: 12
        }
    }

    // ---- Menüs ------------------------------------------------------------------
    function fileItemMenu() {
        const one = fm.selectedCount === 1
        return [
            { label: I18n.tr("Öffnen"), icon: "open", key: "Enter", act: "fm.openSelection()" },
            { label: I18n.tr("Öffnen mit …"), icon: "open", enabled: fm.selectedFilePaths().length > 0, act: "win.openWith()" },
            { sep: true },
            { label: I18n.tr("Ausschneiden"), icon: "cut", key: I18n.tr("Strg+X"), act: "fm.cutSelection()" },
            { label: I18n.tr("Kopieren"), icon: "copy", key: I18n.tr("Strg+C"), act: "fm.copySelection()" },
            { sep: true },
            { label: I18n.tr("Umbenennen"), icon: "rename", key: "F2", enabled: one, act: "win.rename()" },
            { label: I18n.tr("In den Papierkorb"), icon: "trash", key: I18n.tr("Entf"), act: "win.loeschen()" },
            { sep: true },
            { label: I18n.tr("Eigenschaften"), icon: "info", key: "Alt+Enter", act: "win.properties()" }
        ]
    }
    // Rechtsklick auf eine Server-Verknüpfung (Dieser PC und Seitenleiste)
    property var menuDrive: ({})
    function openServerMenu(drive, index, src, mx, my) {
        menuDrive = drive
        if (drive.server !== true && drive.cloud !== true) {
            // Festplatte, SSD, USB-Stick: eigener Name nur für dich, das Laufwerk bleibt unverändert
            serverMenu.items = [
                { label: drive.mounted || drive.system ? I18n.tr("Öffnen") : I18n.tr("Verbinden"), icon: "open", act: "fm.openDrive(" + index + ")" },
                { label: I18n.tr("Umbenennen (nur für dich) …"), icon: "rename", enabled: !!drive.key, act: "win.renameDriveName()" },
                { label: I18n.tr("Ursprünglichen Namen zeigen"), icon: "undo", enabled: !!drive.original && drive.name !== drive.original, act: "win.resetDriveName()" }
            ].concat(drive.removable && drive.mounted ? [{ sep: true }, { label: I18n.tr("Auswerfen"), icon: "eject", act: "fm.ejectDrive(" + index + ")" }] : [])
            serverMenu.openAt(src, mx, my)
            return
        }
        if (drive.cloud === true) return
        if (drive.gibeon === true) {
            // Freigabe vom Gibeon Server: Umbenennen gilt nur für dich und nur für diese Verknüpfung
            serverMenu.items = [
                { label: I18n.tr("Öffnen"), icon: "open", act: "fm.openDrive(" + index + ")" },
                { label: I18n.tr("Umbenennen (nur für dich) …"), icon: "rename", act: "win.renameShare()" },
                { label: I18n.tr("Ursprünglichen Namen zeigen"), icon: "undo", enabled: drive.name !== drive.share, act: "win.resetShareName()" },
                { sep: true },
                { label: I18n.tr("Trennen"), icon: "eject", enabled: drive.mounted, act: "fm.ejectDrive(" + index + ")" },
                { label: I18n.tr("Im Dateibrowser ausblenden"), icon: "close", act: "win.hideShares()" }
            ]
            serverMenu.openAt(src, mx, my)
            return
        }
        serverMenu.items = [
            { label: drive.mounted ? I18n.tr("Öffnen") : I18n.tr("Verbinden"), icon: "open", act: "fm.openDrive(" + index + ")" },
            { label: I18n.tr("Trennen"), icon: "eject", enabled: drive.mounted, act: "fm.ejectDrive(" + index + ")" },
            { sep: true },
            { label: I18n.tr("Verknüpfung entfernen"), icon: "trash", act: "win.askRemoveServer()" }
        ]
        serverMenu.openAt(src, mx, my)
    }
    function askRemoveServer() { removeServerDialog.open() }
    function renameShare() {
        const d = menuDrive
        nameDialog.ask(I18n.tr("Verknüpfung umbenennen"), I18n.tr("Umbenennen"), d.name, (n) => fm.renameServerShare(d.share, n))
    }
    function resetShareName() { fm.renameServerShare(menuDrive.share, "") }
    function renameDriveName() {
        const d = menuDrive
        nameDialog.ask(I18n.tr("Laufwerk umbenennen (nur für dich)"), I18n.tr("Umbenennen"), d.name, (n) => fm.renameDrive(d.key, n))
    }
    function resetDriveName() { fm.renameDrive(menuDrive.key, "") }
    function hideShares() { fm.hideServerShares(menuDrive.share) }
    function trashItemMenu() {
        return [
            { label: I18n.tr("Wiederherstellen"), icon: "restore", key: "Enter", act: "fm.restoreSelection()" },
            { label: I18n.tr("Eigenschaften"), icon: "info", key: "Alt+Enter", act: "win.properties()" }
        ]
    }

    // Menü-Einträge tragen den auszuführenden Befehl als Text
    function run(act) {
        const f = new Function("fm", "win", act)
        f(fm, win)
    }

    MenuPopup { id: itemMenu; onTriggered: (act) => win.run(act) }

    MenuPopup {
        id: bgMenu
        onTriggered: (act) => win.run(act)
        items: [
            { label: I18n.tr("Neuer Ordner"), icon: "folder-plus", key: I18n.tr("Strg+⇧+N"), act: "win.newFolder()" },
            { label: I18n.tr("Neues Textdokument"), icon: "file-plus", act: "win.newTextFile()" },
            { sep: true },
            { label: I18n.tr("Einfügen"), icon: "paste", key: I18n.tr("Strg+V"), enabled: fm.canPaste, act: "fm.paste()" },
            { label: I18n.tr("Alles auswählen"), icon: "select-all", key: I18n.tr("Strg+A"), act: "fm.selectAll()" },
            { sep: true },
            { label: I18n.tr("Terminal hier öffnen"), icon: "terminal", act: "fm.openTerminalHere()" },
            { label: I18n.tr("Aktualisieren"), icon: "refresh", key: "F5", act: "fm.refresh()" }
        ]
    }

    MenuPopup {
        id: newMenu
        onTriggered: (act) => win.run(act)
        width: 230
        items: [
            { label: I18n.tr("Ordner"), icon: "folder-plus", key: I18n.tr("Strg+⇧+N"), act: "win.newFolder()" },
            { label: I18n.tr("Textdokument"), icon: "file-plus", act: "win.newTextFile()" }
        ]
    }

    NameDialog { id: nameDialog }

    // „Öffnen mit“ – Auswahl einer installierten App
    Popup {
        id: openWithDialog
        anchors.centerIn: Overlay.overlay
        width: 480
        height: Math.min(620, win.height - 60)
        modal: true
        focus: true
        padding: 22
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: 16; color: Theme.raised; border.color: Theme.hairline }
        contentItem: OpenWithPanel {
            id: openWithPanel
            chooser: openWith
            onFinished: openWithDialog.close()
        }
    }
    // Rückfrage aus dem Orbit-Modul (gleichnamige eigene Datei gab es früher – sie wurde
    // vom Modul überdeckt, deshalb tat „Papierkorb leeren“ nichts)
    ConfirmDialog {
        id: confirmDialog
        title: I18n.tr("Papierkorb leeren?")
        text: I18n.tr("Alle Dateien im Papierkorb werden endgültig gelöscht. Das kann nicht rückgängig gemacht werden.")
        confirmText: I18n.tr("Endgültig löschen")
        danger: true
        onConfirmed: fm.emptyTrash()
    }
    ConfirmDialog {
        id: deleteDialog
        title: I18n.tr("Endgültig löschen?")
        text: I18n.tr("Hier gibt es keinen Papierkorb (Freigabe auf dem Server). Die ausgewählten Dateien werden endgültig gelöscht – das kann nicht rückgängig gemacht werden.")
        confirmText: I18n.tr("Endgültig löschen")
        danger: true
        onConfirmed: fm.deleteSelection()
    }
    PropertiesDialog { id: propsDialog }
    ServerDialog { id: serverDialog }
    MenuPopup { id: serverMenu; onTriggered: (act) => win.run(act) }
    ConfirmDialog {
        id: removeServerDialog
        title: I18n.tr("Verknüpfung entfernen?")
        text: I18n.tr("„%1“ verschwindet aus „Geräte“ und das gespeicherte Passwort wird gelöscht. Die Dateien auf dem Server bleiben, wie sie sind.").arg(win.menuDrive.name || "")
        confirmText: I18n.tr("Entfernen")
        danger: true
        onConfirmed: fm.removeServer(win.menuDrive.id)
    }
}
