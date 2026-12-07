import QtQuick
import NativeLauncher

// The launcher's mark: a red speed chevron and a gold bar on a black tile.
Item {
    id: mark
    property real size: 38
    width: size
    height: size

    Rectangle {
        anchors.fill: parent
        radius: mark.size * 0.26
        gradient: Gradient {
            GradientStop { position: 0; color: "#24242c" }
            GradientStop { position: 1; color: "#0a0a0d" }
        }
        border.color: Theme.alpha(Theme.accent, 0.6)
        border.width: Math.max(1, mark.size / 38)
    }
    Item {
        anchors.fill: parent
        anchors.margins: mark.size * 0.08
        clip: true
        Repeater {
            model: 3
            Rectangle {
                required property int index
                width: mark.size * 0.16
                height: mark.size * 0.62
                x: mark.size * (0.14 + index * 0.17)
                y: mark.size * 0.11
                radius: width * 0.2
                rotation: 22
                color: index === 2 ? Theme.highlight : Theme.accent
                opacity: index === 0 ? 0.55 : 1
            }
        }
    }
}
