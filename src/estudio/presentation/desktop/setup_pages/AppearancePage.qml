import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets
import ".." as Desktop

ColumnLayout {
    id: stepRoot
    objectName: "setupStepAppearance"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    property alias weatherPreview: setupSkyOptions.previewWeather
    property alias cardPreview: setupSkyOptions
    spacing: stepRoot.windowContext.cardSpacing
    Widgets.Card { themeWindow: stepRoot.windowContext; objectName: "setupAppearanceCard"; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "sun"; label: "Tema y color de acento" }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Tema" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "theme"; selected: stepRoot.windowContext.form.theme; model: [{value:"sky",label:"Según el cielo"},{value:"system",label:"Según el sistema"},{value:"light",label:"Claro"},{value:"dark",label:"Oscuro"}] }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Color de acento" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "accent"; selected: stepRoot.windowContext.form.accent; disabledIndexes: stepRoot.windowContext.theme.systemAccentAvailable ? [] : [2]; model: [{value:"solar",label:"Según el cielo"},{value:"jornada",label:"Azul Jornada"},{value:"system",label:stepRoot.windowContext.theme.systemAccentAvailable?"Según el sistema":"Según el sistema (no disponible)"}] }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "El asistente recorre un día de Jornada. Si eliges un tema o acento fijo, se aplicará desde ahora; al entrar en Estudio, el cielo seguirá la hora y ubicación reales." }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Ubicación aproximada del cielo" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "city"; selected: stepRoot.windowContext.form.city; model: stepRoot.windowContext.form.cities }
        Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Detectar ubicación aproximada por IP"; onClicked: stepRoot.windowContext.requestLocation() }
        Widgets.Rule { themeWindow: stepRoot.windowContext;}
        Desktop.SkyPreferences {
            id: setupSkyOptions
            objectName: "setupSkyPreferences"; Layout.fillWidth: true
            fullBackgroundPreview: true
            prefs: stepRoot.windowContext.form; colors: stepRoot.windowContext.theme; skyState: stepRoot.windowContext.solar
            active: stepRoot.windowContext.visible && stepRoot.windowContext.visibility !== Window.Minimized
            onPreferenceChanged: function(key,value) { stepRoot.setupBackend.setValue(key,value) }
        }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "settings"; label: "Panel de actividad" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; objectName: "setupActivityChoice"; setting: "panel"; selected: stepRoot.windowContext.form.panel; model: [{value:"quick",label:"Widget rápido"},{value:"compact",label:"Compacto"}] }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Vista previa" }
        RowLayout {
            Layout.fillWidth: true; spacing: 14
            Rectangle {
                // Same sidebar width and insets as the real application.
                Layout.preferredWidth: 216; Layout.minimumWidth: 216
                implicitHeight: activityPreview.implicitHeight + 30
                radius: 15; color: stepRoot.windowContext.sidebar
                Desktop.ActivityPanel {
                    id: activityPreview
                    objectName: "setupActivityPreview"
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                    anchors.margins: 15; height: implicitHeight
                    paletteData: stepRoot.windowContext.theme; uiFamily: stepRoot.buttonFont
                    quick: stepRoot.windowContext.form.panel === "quick"
                    kind: "idle"; activityLabel: "En espera"; description: "Micrófono inactivo"
                    nextClassText: "Próxima franja · Lunes · 09:00\nProgramación"
                    modelText: "Whisper local"
                    primaryText: "Abrir grabadora"; secondaryText: "Activar automático"
                    preview: true
                    property Item shadowItem: Widgets.SoftShadow { themeWindow: stepRoot.windowContext; parent: activityPreview; opacity: stepRoot.windowContext.darkTheme ? .65 : .55 }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.alignment: Qt.AlignVCenter; spacing: 7
                Shared.Body { themeWindow: stepRoot.windowContext; Layout.fillWidth: true; font.weight: Font.DemiBold; text: stepRoot.windowContext.form.panel === "quick" ? "Widget rápido" : "Compacto" }
                Widgets.Hint { themeWindow: stepRoot.windowContext; text: stepRoot.windowContext.form.panel === "quick" ? "Incluye la próxima clase, el motor de transcripción y un acceso directo a la escucha automática." : "Muestra el estado y la acción principal, ocupando menos espacio en la barra lateral." }
                Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Ejemplo visual con datos ficticios. No activa el micrófono ni ejecuta acciones." }
            }
        }
    }
}
