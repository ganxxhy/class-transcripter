import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets

ColumnLayout {
    id: stepRoot
    objectName: "setupStepProvider"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: stepRoot.windowContext.cardSpacing
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "doc"; label: "Resúmenes automáticos" }
        Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "autoSummaries"; text: "Generar resúmenes automáticamente"; checked: stepRoot.windowContext.form.autoSummaries }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Desactivado por defecto. Si lo activas, se enviará texto al proveedor configurado y puede consumir tokens o cuota." }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "settings"; label: "Proveedor de inteligencia artificial" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; id: providerChoice; setting: "provider"; selected: stepRoot.windowContext.form.provider; model: [{value:"off",label:"Sin proveedor de resúmenes"},{value:"chatgpt",label:"Cuenta de ChatGPT"},{value:"claude",label:"Claude API"},{value:"gemini",label:"Gemini API"},{value:"openai",label:"Servidor compatible con OpenAI"}] }
        ColumnLayout { Layout.fillWidth: true; visible: stepRoot.windowContext.form.provider==="chatgpt"
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Conectar ChatGPT / consultar modelos"; primary: true; onClicked: stepRoot.setupBackend.connectChat() }
            Shared.SkeletonBlock { themeWindow: stepRoot.windowContext; objectName: "setupChatModelsSkeleton"; lines: 2; visible: stepRoot.windowContext.form.workerKind === "chatModels" && !stepRoot.windowContext.form.chatModels.length }
            Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Modelos autorizados"; visible: stepRoot.windowContext.form.chatModels.length>0 }
            Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "aiModel"; selected: stepRoot.windowContext.form.aiModel; model: stepRoot.windowContext.form.chatModels; visible: stepRoot.windowContext.form.chatModels.length>0 }
        }
        ColumnLayout { Layout.fillWidth: true; visible: stepRoot.windowContext.form.provider!=="off"
            Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Modelo de IA" }
            Shared.JField { themeWindow: stepRoot.windowContext; Layout.fillWidth: true; text: stepRoot.windowContext.form.aiModel; placeholderText: "Modelo"; onTextEdited: stepRoot.setupBackend.setValue("aiModel",text) }
            Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "URL del servidor"; visible: stepRoot.windowContext.form.provider==="openai" }
            Shared.JField { themeWindow: stepRoot.windowContext; Layout.fillWidth: true; visible: stepRoot.windowContext.form.provider==="openai"; text: stepRoot.windowContext.form.endpoint; onTextEdited: stepRoot.setupBackend.setValue("endpoint",text); placeholderText: "http://localhost:11434/v1" }
            Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Clave API (si es necesaria)"; visible: stepRoot.windowContext.form.provider!=="chatgpt" }
            Shared.JField { themeWindow: stepRoot.windowContext; id: keyField; Layout.fillWidth: true; visible: stepRoot.windowContext.form.provider!=="chatgpt"; echoMode: TextInput.Password; placeholderText: "Opcional si ya está configurada"; onTextEdited: stepRoot.setupBackend.setValue("apiKey",text); property string selectedProvider: stepRoot.windowContext.form.provider; onSelectedProviderChanged: text="" }
        }
        Widgets.Info { themeWindow: stepRoot.windowContext; message: "No es necesario conectar una cuenta para transcribir tus clases. Puedes configurar el proveedor más adelante." }
        Widgets.AdvancedOptions { themeWindow: stepRoot.windowContext;
            description: "Integración opcional con Claude Desktop (MCP)"
            Widgets.DesktopSwitch { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; preference: "mcpEnabled"; text: "Permitir que Claude Desktop consulte mis clases"; checked: stepRoot.windowContext.form.mcpEnabled; enabled: !stepRoot.windowContext.form.mcp.isolated && !stepRoot.windowContext.form.mcp.invalid && !!stepRoot.windowContext.form.mcp.available }
            Widgets.Hint { themeWindow: stepRoot.windowContext; text: stepRoot.windowContext.form.mcp.isolated ? "No disponible en perfiles aislados." : stepRoot.windowContext.form.mcp.invalid ? "La configuración de Claude no es válida; no se modificará." : !stepRoot.windowContext.form.mcp.available ? "Claude Desktop no detectado." : "Independiente del proveedor de resúmenes. Se aplicará al finalizar; reinicia Claude después." }
        }
    }
}
