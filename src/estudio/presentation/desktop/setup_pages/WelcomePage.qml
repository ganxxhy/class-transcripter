import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets

ColumnLayout {
    id: stepRoot
    objectName: "setupStepWelcome"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: stepRoot.windowContext.cardSpacing
    Rectangle {
        Layout.fillWidth: true; implicitHeight: 154; radius: 18; color: Qt.rgba(stepRoot.windowContext.surface.r,stepRoot.windowContext.surface.g,stepRoot.windowContext.surface.b,stepRoot.windowContext.effectiveCardOpacity)
        RowLayout { anchors.fill: parent; anchors.margins: 20; spacing: 18
            Shared.JIcon { themeWindow: stepRoot.windowContext; symbol: "sun"; Layout.preferredWidth: 78; Layout.preferredHeight: 78; sourceSize: Qt.size(112, 112) }
            ColumnLayout { Layout.fillWidth: true; spacing: 8
                Shared.Head { themeWindow: stepRoot.windowContext; headingFont: stepRoot.headingFont; Layout.fillWidth: true; text: "Tus clases, organizadas."; font.pixelSize: 26 }
                Shared.Body { themeWindow: stepRoot.windowContext; Layout.fillWidth: true; text: "Graba, transcribe y convierte tus clases en apuntes con Estudio." }
            }
        }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true; Shared.Section { themeWindow: stepRoot.windowContext; symbol: "mic"; label: "Transcripción local" } Widgets.Hint { themeWindow: stepRoot.windowContext; text: "El audio se procesa en tu equipo. Solo se conserva si decides guardar las grabaciones." } }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true; Shared.Section { themeWindow: stepRoot.windowContext; symbol: "doc"; label: "Inteligencia artificial opcional" } Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Si eliges un servicio externo, el texto puede enviarse al proveedor y consumir sus límites o créditos." } }
    Widgets.Info { themeWindow: stepRoot.windowContext; symbol: "shield-alert"; warning: true; message: "Antes de grabar, asegúrate de contar con permiso del profesorado y cumplir las normas de tu universidad. Estudio te pedirá confirmación antes de activar la escucha." }
    Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Puedes saltar pasos, cerrar el asistente y retomarlo después. Todo se puede modificar desde Ajustes."; color: stepRoot.windowContext.solar.muted }
}
