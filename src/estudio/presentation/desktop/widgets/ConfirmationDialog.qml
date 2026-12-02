import QtQuick
import QtQuick.Controls
import "../controls" as Shared

JDialog {
    id: confirmation
    property string message: ""
    contentItem: Shared.Body { themeWindow: confirmation.themeWindow; text: confirmation.message }
}
