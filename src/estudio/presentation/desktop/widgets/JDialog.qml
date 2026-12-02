import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Dialog {
    id: panel
    required property var themeWindow
    required property string headingFont
    required property string buttonFont
    required property real statusBarHeight
    popupType: Popup.Item
    padding: 20
    property bool countedModal: false
    onVisibleChanged: {
        var next = visible && modal
        if (next !== countedModal) {
            panel.themeWindow.modalDepth = Math.max(0, panel.themeWindow.modalDepth + (next ? 1 : -1))
            countedModal = next
        }
    }
    background: Rectangle { color: panel.themeWindow.surface; radius: 20; border.width: 0; SoftShadow { themeWindow: panel.themeWindow } }
    header: Label { text: panel.title; color: panel.themeWindow.ink; font.family: panel.headingFont; font.pixelSize: 21; font.weight: Font.DemiBold; padding: 20; bottomPadding: 5; wrapMode: Text.Wrap }
    footer: DialogButtonBox { spacing: 9; padding: 16; alignment: Qt.AlignRight; delegate: JButton { themeWindow: panel.themeWindow; buttonFont: panel.buttonFont; primary: DialogButtonBox.buttonRole === DialogButtonBox.AcceptRole } background: Rectangle { color: "transparent" } }
    Overlay.modal: Item {
        // Keep the modal input barrier, but leave the status bar visually untouched.
        Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: Math.max(0,parent.height-panel.statusBarHeight); color: panel.themeWindow.darkTheme ? "#99152237" : "#99F0F5FC" }
    }
    Component.onCompleted: {
        var ok = standardButton(Dialog.Ok); if (ok) ok.text = "Aceptar"
        var save = standardButton(Dialog.Save); if (save) save.text = "Guardar"
        var cancel = standardButton(Dialog.Cancel); if (cancel) cancel.text = "Cancelar"
    }
}
