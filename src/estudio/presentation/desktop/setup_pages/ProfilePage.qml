import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets

ColumnLayout {
    id: stepRoot
    objectName: "setupStepProfile"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: stepRoot.windowContext.cardSpacing
    Widgets.Card { themeWindow: stepRoot.windowContext;
        Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "book"; label: "Tu perfil" }
        RowLayout { Layout.fillWidth: true; spacing: 14
            Rectangle { Layout.preferredWidth: 70; Layout.preferredHeight: 70; radius: 35; color: stepRoot.windowContext.selectedColor
                Image { anchors.fill: parent; source: stepRoot.windowContext.form.avatar; visible: stepRoot.windowContext.form.avatar!==""; fillMode: Image.PreserveAspectFit }
                Shared.Head { themeWindow: stepRoot.windowContext; headingFont: stepRoot.headingFont; anchors.centerIn: parent; visible: !stepRoot.windowContext.form.avatar; text: stepRoot.windowContext.form.name.trim().slice(0,1).toUpperCase() || "?"; color: stepRoot.windowContext.blue }
            }
            ColumnLayout { Layout.fillWidth: true; Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Elegir foto"; onClicked: stepRoot.setupBackend.chooseAvatar() } Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Opcional · Se guarda localmente." } }
        }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Nombre" }
        Shared.JField { themeWindow: stepRoot.windowContext; objectName: "setupName"; Layout.fillWidth: true; placeholderText: "Cómo quieres que te llamemos"; text: stepRoot.windowContext.form.name; maximumLength: 120; onTextEdited: stepRoot.setupBackend.setValue("name",text) }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Estudios" }
        Shared.JField { themeWindow: stepRoot.windowContext; Layout.fillWidth: true; placeholderText: "Ej. Ingeniería informática"; text: stepRoot.windowContext.form.studies; maximumLength: 160; onTextEdited: stepRoot.setupBackend.setValue("studies",text) }
    }
}
