pragma Singleton
import QtQuick
import NativeLauncher.Backend

// Design tokens: near-black surfaces with the Mega Drive's red as the accent,
// gold for highlights and the logo's chrome; colour is otherwise used sparingly.
QtObject {
    readonly property color bg: "#070709"
    readonly property color bgRaised: "#0c0c10"
    readonly property color sidebar: "#09090c"
    readonly property color surface: "#121217"
    readonly property color surfaceHigh: "#191920"
    readonly property color surfaceHover: "#22222b"
    readonly property color surfaceSunken: "#0d0d11"
    readonly property color border: "#25252f"
    readonly property color borderStrong: "#3a3a48"
    readonly property color accent: "#e3262e"
    readonly property color accentMid: "#ef4a4f"
    readonly property color accentBright: "#ff6a6e"
    readonly property color accentAlt: "#ff8a5c"
    readonly property color accentDeep: "#8e1117"
    readonly property color highlight: "#f5c542"
    readonly property color text: "#f4f4f7"
    readonly property color textMuted: "#a9a9b8"
    readonly property color textFaint: "#6c6c7c"
    readonly property color success: "#3fcf8e"
    readonly property color warning: "#f5a524"
    readonly property color danger: "#ff5f6d"
    readonly property color info: "#7fb2ff"
    // Pad button colours (decoration only).
    readonly property var deco: ["#e3262e", "#f5c542", "#9aa0ad", "#5b8cff"]
    readonly property color backdropA: "#e3262e"
    readonly property color backdropB: "#7a3cff"

    readonly property real coverAspect: 1.36  // game case height / width
    readonly property int radiusSmall: 6
    readonly property int radius: 10
    readonly property int radiusLarge: 16
    readonly property int gap: 16
    readonly property int pagePadding: 32

    readonly property int captionSize: 12
    readonly property int bodySize: 14
    readonly property int subtitleSize: 16
    readonly property int titleSize: 20
    readonly property int headlineSize: 28

    readonly property bool reduceMotion: Launcher.reduceMotion
    readonly property int fast: reduceMotion ? 0 : 130
    readonly property int normal: reduceMotion ? 0 : 220

    function alpha(c: color, a: real): color { return Qt.rgba(c.r, c.g, c.b, a) }
    function hex(c) { return c.toString().slice(1, 7) }
    // Texts produced by the backend and the importer are English; the catalog translates them.
    function tr(text) { return text ? qsTranslate("Backend", text) : "" }

    function statusLabel(status) {
        switch (status) {
        case "pending": return qsTr("Identifying…")
        case "ready": return qsTr("Ready")
        case "unsupported": return qsTr("Not supported yet")
        case "invalid": return qsTr("Not recognized")
        case "missing": return qsTr("File missing")
        }
        return status
    }
    function statusColor(status) {
        switch (status) {
        case "ready": return success
        case "unsupported": return warning
        case "invalid":
        case "missing": return danger
        }
        return textMuted
    }
    function statusIcon(status) {
        switch (status) {
        case "pending": return "clock"
        case "ready": return "check-circle"
        case "unsupported": return "layers"
        case "invalid": return "alert"
        case "missing": return "x-circle"
        }
        return "info"
    }
    function reasonText(code, arg) {
        switch (code) {
        case "bios-region": return qsTr("This BIOS is for region %1. The Mega-CD profile is qualified with the NTSC-U BIOS only.").arg(arg)
        case "bios-revision": return qsTr("“%1” is a BIOS revision no Mega-CD profile has qualified (Model 1 and Model 2 CD2 boot ROMs are accepted).").arg(arg)
        case "bios-model": return qsTr("“%1” is not the Mega-CD boot ROM the CLI accepts.").arg(arg)
        }
        return ""
    }
    function statusDescription(entry) {
        if (!entry || !entry.status) return ""
        switch (entry.status) {
        case "pending": return qsTr("The project's importer is reading the file header.")
        case "ready": return qsTr("Identified by the importer. Prepare compiles a native machine offline; Play starts it. Compatibility of each game is not certified.")
        case "unsupported": return reasonText(entry.reasonCode, entry.reasonArg)
        case "invalid": return tr(entry.error) || qsTr("The importer did not accept this file.")
        case "missing": return qsTr("The registered file is not accessible. Reconnect its drive or remove the entry.")
        }
        return ""
    }
    function resultLabel(result) {
        switch (result) {
        case "ok": return qsTr("Last run finished normally")
        case "aot-miss": return qsTr("Last session stopped at unprepared code")
        case "failed": return qsTr("Last run failed")
        case "stopped": return qsTr("Last run was stopped")
        }
        return ""
    }
    function regionName(region) {
        switch (region) {
        case "NTSC-U": return qsTr("North America")
        case "NTSC-J": return qsTr("Japan")
        case "PAL": return qsTr("Europe / PAL")
        case "NTSC-KR": return qsTr("South Korea")
        case "NTSC-BR": return qsTr("Brazil")
        case "NTSC-ROC": return qsTr("Taiwan")
        }
        return region
    }
    function regionShort(region) {
        switch (region) {
        case "NTSC-U": return "USA"
        case "NTSC-J": return "JPN"
        case "PAL": return "PAL"
        case "NTSC-KR": return "KOR"
        case "NTSC-BR": return "BRA"
        }
        return region
    }
    function systemName(system) {
        switch (system) {
        case "megadrive": return "Mega Drive"
        case "32x": return "32X"
        case "mega-cd": return "Mega-CD"
        }
        return system
    }
}
