import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared
import "../widgets" as Widgets

ColumnLayout {
    id: loadingRoot
    required property var windowContext
    required property string headingFont
    spacing: loadingRoot.windowContext.cardSpacing
    Widgets.PageTitle { themeWindow: loadingRoot.windowContext; headingFont: loadingRoot.headingFont; label: "Preparando Estudio"; description: "Cargando tus clases y ajustes…" }
    Widgets.Card { themeWindow: loadingRoot.windowContext; Layout.fillWidth: true; Shared.SkeletonBlock { themeWindow: loadingRoot.windowContext; objectName: "startupSkeleton"; lines: 5 } }
    Widgets.Card { themeWindow: loadingRoot.windowContext; Layout.fillWidth: true; Shared.SkeletonBlock { themeWindow: loadingRoot.windowContext; lines: 3 } }
}
