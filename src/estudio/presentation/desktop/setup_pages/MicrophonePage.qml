import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets

ColumnLayout {
    id: stepRoot
    objectName: "setupStepMicrophone"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: stepRoot.windowContext.cardSpacing
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "mic"; label: "Entrada de audio" }
        Shared.SkeletonBlock { themeWindow: stepRoot.windowContext; objectName: "setupMicSkeleton"; lines: 2; visible: stepRoot.windowContext.form.workerKind === "mics" && !stepRoot.windowContext.form.micsChecked }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "microphone"; model: stepRoot.windowContext.form.microphones; selected: stepRoot.windowContext.form.microphone; visible: !(stepRoot.windowContext.form.workerKind === "mics" && !stepRoot.windowContext.form.micsChecked); enabled: !stepRoot.windowContext.form.micTesting }
        RowLayout { Layout.fillWidth: true
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Detectar micrófonos"; enabled: !stepRoot.windowContext.form.micTesting; onClicked: stepRoot.setupBackend.detectMics() }
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; objectName: "setupTestMic"; text: stepRoot.windowContext.form.micTesting ? "Terminar prueba" : "Probar micrófono"; primary: true; onClicked: stepRoot.setupBackend.testMic() }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 60; radius: 13; color: stepRoot.windowContext.paper
            RowLayout { anchors.fill: parent; anchors.margins: 12; spacing: 10
                Shared.JIcon { themeWindow: stepRoot.windowContext; symbol: "mic"; Layout.preferredWidth: 22; Layout.preferredHeight: 22 }
                RowLayout { Layout.fillWidth: true; spacing: 3
                    Repeater { model: 32
                        Rectangle { required property int index; Layout.fillWidth: true; implicitHeight: 25; radius: 3; color: stepRoot.setupBackend.audioLevel*32>index ? stepRoot.windowContext.accent : stepRoot.windowContext.line; Behavior on color { ColorAnimation { duration: 60 } } }
                    }
                }
            }
        }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: stepRoot.windowContext.form.micTesting ? stepRoot.windowContext.form.micName+" · Audio descartado" : "La prueba no guarda ni transcribe audio." }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "settings"; label: "Grabación" }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "saveAudio"; text: "Conservar el audio de las clases"; checked: stepRoot.windowContext.form.saveAudio }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Desactivado por defecto para ahorrar espacio. Las transcripciones se conservan." }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; objectName: "setupAutoListen"; preference: "autoListen"; text: "Activar escucha automática al abrir Estudio"; checked: stepRoot.windowContext.form.autoListen; enabled: stepRoot.windowContext.form.scheduleValid }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: stepRoot.windowContext.form.scheduleValid ? "Se pedirá permiso antes de activar el micrófono." : "Configura un horario antes de activar esta opción." }
        Widgets.AdvancedOptions { themeWindow: stepRoot.windowContext;
            description: "Márgenes de grabación automática (minutos)"
            GridLayout {
                Layout.fillWidth: true; columns: width>=535 ? 3 : 1; columnSpacing: 8; rowSpacing: 8
                Repeater {
                    model: [{key:"startMargin",label:"Antes de clase"},{key:"breakMargin",label:"Descanso"},{key:"endMargin",label:"Después de clase"}]
                    Rectangle {
                        required property var modelData
                        Layout.fillWidth: true; Layout.preferredWidth: 1; radius: 10; color: stepRoot.windowContext.surface
                        implicitHeight: marginFields.implicitHeight+16
                        ColumnLayout {
                            id: marginFields; anchors.fill: parent; anchors.margins: 8; spacing: 5
                            Shared.Small { themeWindow: stepRoot.windowContext; text: modelData.label; Layout.alignment: Qt.AlignHCenter }
                            Shared.JSpin { themeWindow: stepRoot.windowContext; from: 0; to: 120; editable: true; value: stepRoot.windowContext.form[modelData.key]; Layout.fillWidth: true; Layout.maximumWidth: 168; Layout.alignment: Qt.AlignHCenter; onValueModified: stepRoot.setupBackend.setValue(modelData.key,value) }
                        }
                    }
                }
            }
        }
    }
}
