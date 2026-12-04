import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets

ColumnLayout {
    id: stepRoot
    objectName: "setupStepFinish"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: stepRoot.windowContext.cardSpacing
    Rectangle { Layout.fillWidth: true; implicitHeight: 105; color: Qt.rgba(stepRoot.windowContext.surface.r,stepRoot.windowContext.surface.g,stepRoot.windowContext.surface.b,stepRoot.windowContext.effectiveCardOpacity); radius: 17
        RowLayout { anchors.fill: parent; anchors.margins: 16
            Shared.JIcon { themeWindow: stepRoot.windowContext; symbol: "check"; Layout.preferredWidth: 52; Layout.preferredHeight: 52; sourceSize: Qt.size(64, 64) }
            ColumnLayout { Layout.fillWidth: true; Shared.Head { themeWindow: stepRoot.windowContext; headingFont: stepRoot.headingFont; text: "¡Todo preparado!" } Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Puedes revisar cualquier paso o entrar en Estudio." } }
        }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "settings"; label: "Tus preferencias" }
        Repeater { model: [{label:"Perfil",value:stepRoot.windowContext.form.name||"Pendiente"},{label:"Horario",value:stepRoot.windowContext.form.schedule.length ? stepRoot.windowContext.form.schedule.length + (stepRoot.windowContext.form.schedule.length===1 ? " franja" : " franjas") : "Sin franjas programadas"},{label:"Modelo",value:stepRoot.windowContext.form.model+" · "+stepRoot.windowContext.form.device},{label:"Grabaciones automáticas",value:stepRoot.windowContext.form.autoListen?"Activadas":"Desactivadas"},{label:"Resúmenes automáticos",value:stepRoot.windowContext.form.autoSummaries?"Activados":"Desactivados"},{label:"Proveedor",value:stepRoot.windowContext.form.provider==="off"?"Sin proveedor de resúmenes":stepRoot.windowContext.form.provider},{label:"Integración MCP",value:stepRoot.windowContext.form.mcpEnabled?"Activada":"Desactivada"},{label:"Inicio con el sistema",value:stepRoot.windowContext.form.login?"Activado":"Desactivado"},{label:"Actualizaciones",value:stepRoot.windowContext.form.desktop.downloadUpdates?"Descarga automática":"Descarga manual"}]
            RowLayout { required property var modelData; Layout.fillWidth: true; Shared.Body { themeWindow: stepRoot.windowContext; text: modelData.label; Layout.fillWidth: true } Shared.Body { themeWindow: stepRoot.windowContext; text: modelData.value; color: stepRoot.windowContext.blue; font.weight: Font.DemiBold; Layout.maximumWidth: 220 } }
        }
    }
    Widgets.Info { themeWindow: stepRoot.windowContext; symbol: "cpu"; message: "Al entrar, Estudio preparará Whisper. Si has dejado algo pendiente, podrás configurarlo desde Ajustes." }
}
