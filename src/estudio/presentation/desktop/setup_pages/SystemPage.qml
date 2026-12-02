import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets

ColumnLayout {
    id: stepRoot
    objectName: "setupStepSystem"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: stepRoot.windowContext.cardSpacing
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "settings"; label: "Comportamiento de la aplicación" }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "login"; text: "Iniciar Estudio al iniciar sesión"; checked: stepRoot.windowContext.form.login; enabled: stepRoot.windowContext.form.loginSupported }
        Widgets.Hint { themeWindow: stepRoot.windowContext; visible: !stepRoot.windowContext.form.loginSupported; text: stepRoot.windowContext.form.loginIsolated ? "No disponible en instancias aisladas de desarrollo: evita crear registros de inicio de prueba." : "El sistema no permite configurar el inicio automático." }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Al iniciar con el sistema" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "startup"; selected: stepRoot.windowContext.form.desktop.startup; enabled: stepRoot.windowContext.form.login; disabledIndexes: stepRoot.windowContext.form.trayAvailable ? [] : [1]; model: [{value:"window",label:"Mostrar ventana"},{value:"tray",label:stepRoot.windowContext.form.trayAvailable?"Iniciar en la bandeja":"Bandeja (no disponible)"},{value:"minimize",label:"Minimizado en la barra de tareas"}] }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Al cerrar la ventana" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "close"; selected: stepRoot.windowContext.form.desktop.close; disabledIndexes: stepRoot.windowContext.form.trayAvailable ? [] : [0]; model: [{value:"tray",label:stepRoot.windowContext.form.trayAvailable?"Minimizar a la bandeja":"Bandeja (no disponible)"},{value:"minimize",label:"Minimizar a la barra de tareas"},{value:"exit",label:"Salir de Estudio"},{value:"ask",label:"Preguntar cada vez"}] }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Si no hay bandeja compatible, se utilizará la barra de tareas. El inicio de sesión no activa el micrófono." }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "check"; label: "Notificaciones" }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "notifications"; text: "Notificaciones del sistema"; checked: stepRoot.windowContext.form.desktop.notifications }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "backgroundOnly"; text: "Notificar solo en segundo plano"; checked: stepRoot.windowContext.form.desktop.backgroundOnly; enabled: stepRoot.windowContext.form.desktop.notifications }
        Repeater { model: [{key:"recording",label:"Inicio y fin de grabación"},{key:"transcription",label:"Transcripciones completadas"},{key:"summary",label:"Resúmenes disponibles"},{key:"upcoming",label:"Avisar de próximas clases"},{key:"error",label:"Errores importantes"},{key:"warning",label:"Advertencias técnicas"}]
            Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; required property var modelData; preference: modelData.key; text: modelData.label; checked: stepRoot.windowContext.form.desktop.categories[modelData.key]; enabled: stepRoot.windowContext.form.desktop.notifications }
        }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "settings"; label: "Actualizaciones" }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "checkUpdates"; text: "Comprobar actualizaciones automáticamente"; checked: stepRoot.windowContext.form.desktop.checkUpdates }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "update"; text: "Notificar nuevas versiones"; checked: stepRoot.windowContext.form.desktop.categories.update }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "downloadUpdates"; text: "Descargar actualizaciones automáticamente"; checked: stepRoot.windowContext.form.desktop.downloadUpdates }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "La instalación siempre requiere confirmación. No interrumpe grabaciones ni tareas en curso." }
    }
}
