import QtQuick
import NativeLauncher
import NativeLauncher.Backend

// Local artwork when the user has some, otherwise a generated game case: black
// plastic, a band coloured by system and a title panel derived from the title.
// Original artwork only; it does not reproduce any retail packaging.
Item {
    id: art
    property string cover: ""
    property string title: ""
    property string region: ""
    property string caption: ""   // system name: Mega Drive, 32X, Mega-CD
    property bool dimmed: false
    property bool compact: false  // thumbnails: shapes only
    property real radius: Theme.radius
    readonly property real aspect: Theme.coverAspect
    readonly property bool hasImage: cover.length > 0 && image.status === Image.Ready

    readonly property var panelPalettes: [
        ["#e3262e", "#3a0609"], ["#2f6bff", "#08173f"], ["#f59e0b", "#4a1d03"], ["#18b47b", "#052e20"],
        ["#a855f7", "#2a0b47"], ["#06b6d4", "#032c38"], ["#f43f5e", "#3f0a1c"], ["#84cc16", "#1d2e05"]
    ]
    function hash(text) {
        let h = 7
        for (let i = 0; i < text.length; ++i) h = (h * 31 + text.charCodeAt(i)) | 0
        return Math.abs(h)
    }
    readonly property var colors: panelPalettes[hash(title) % panelPalettes.length]
    readonly property color band: caption === "32X" ? "#f5c542" : caption === "Mega-CD" ? "#3d7bff" : Theme.accent

    // Case
    Rectangle {
        id: shell
        anchors.fill: parent
        visible: !art.hasImage
        radius: art.radius
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#1d1d24" }
            GradientStop { position: 1.0; color: "#08080b" }
        }
        border.color: Theme.alpha("#ffffff", 0.12)

        // System band
        Rectangle {
            id: bandRect
            x: 1
            y: 1
            width: parent.width - 2
            height: parent.height * 0.1
            radius: art.radius - 1
            color: art.band
            Rectangle { // square off the lower corners
                anchors.bottom: parent.bottom
                width: parent.width
                height: parent.radius
                color: parent.color
            }
            Text {
                anchors.left: parent.left
                anchors.leftMargin: shell.width * 0.07
                anchors.verticalCenter: parent.verticalCenter
                visible: !art.compact
                text: art.caption.toUpperCase()
                color: art.caption === "32X" ? "#1a1406" : "#ffffff"
                font.pixelSize: Math.max(7, shell.width * 0.065)
                font.weight: Font.Black
                font.letterSpacing: 1.2
                font.italic: true
            }
            Text {
                anchors.right: parent.right
                anchors.rightMargin: shell.width * 0.07
                anchors.verticalCenter: parent.verticalCenter
                visible: !art.compact
                text: art.region
                color: art.caption === "32X" ? Theme.alpha("#1a1406", 0.75) : Theme.alpha("#ffffff", 0.8)
                font.pixelSize: Math.max(7, shell.width * 0.058)
                font.weight: Font.Bold
            }
        }
        // Title panel
        Rectangle {
            id: panel
            x: parent.width * 0.07
            y: bandRect.y + bandRect.height + parent.height * 0.04
            width: parent.width * 0.86
            height: parent.height * 0.74
            radius: Math.max(3, art.radius * 0.5)
            clip: true
            gradient: Gradient {
                GradientStop { position: 0.0; color: art.colors[0] }
                GradientStop { position: 1.0; color: art.colors[1] }
            }
            border.color: Theme.alpha("#000000", 0.35)

            // Speed stripes
            Repeater {
                model: 5
                Rectangle {
                    required property int index
                    width: panel.width * 1.6
                    height: Math.max(2, panel.height * (0.05 - index * 0.007))
                    x: -panel.width * 0.2
                    y: panel.height * (0.2 + index * 0.085)
                    rotation: -18
                    color: Theme.alpha("#ffffff", 0.16 - index * 0.025)
                }
            }
            // Disc for Mega-CD, chip for 32X
            Rectangle {
                visible: art.caption === "Mega-CD"
                width: panel.width * 0.62
                height: width
                radius: width / 2
                x: panel.width * 0.48
                y: -panel.height * 0.06
                color: Theme.alpha("#ffffff", 0.10)
                border.color: Theme.alpha("#ffffff", 0.22)
                Rectangle {
                    anchors.centerIn: parent
                    width: parent.width * 0.22
                    height: width
                    radius: width / 2
                    color: Theme.alpha("#000000", 0.35)
                }
            }
            Text {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.margins: panel.width * 0.08
                visible: !art.compact
                text: art.title
                color: "#ffffff"
                style: Text.Raised
                styleColor: Theme.alpha("#000000", 0.4)
                font.pixelSize: Math.max(10, panel.width * 0.11)
                font.weight: Font.Black
                font.italic: true
                wrapMode: Text.WordWrap
                maximumLineCount: 4
                elide: Text.ElideRight
                lineHeight: 0.95
            }
        }
        // Spine ridge
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: parent.height * 0.035
            width: parent.width * 0.3
            height: Math.max(2, parent.height * 0.012)
            radius: height / 2
            color: Theme.alpha("#ffffff", 0.14)
        }
    }
    Rectangle {
        anchors.fill: parent
        visible: art.hasImage
        radius: art.radius
        color: Theme.surfaceSunken
        border.color: Theme.alpha("#ffffff", 0.08)
    }
    Image {
        id: image
        anchors.fill: parent
        anchors.margins: 1
        visible: art.hasImage
        source: art.cover
        asynchronous: true
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
        smooth: true
        mipmap: true
    }
    Rectangle {
        anchors.fill: parent
        radius: art.radius
        visible: art.dimmed
        color: Theme.alpha("#000000", 0.5)
    }
}
