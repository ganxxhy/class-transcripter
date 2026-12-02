import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets

ColumnLayout {
    id: stepRoot
    objectName: "setupStepTranscription"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: stepRoot.windowContext.cardSpacing
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "mic"; label: "Modelo de voz" }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Modelo Whisper" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "model"; selected: stepRoot.windowContext.form.model; model: [{value:"auto",label:"Automático · recomendado"},{value:"small",label:"small · aprox. 0,5 GB"},{value:"medium",label:"medium · aprox. 1,5 GB"},{value:"large-v3-turbo",label:"large-v3-turbo · aprox. 1,6 GB"},{value:"large-v3",label:"large-v3 · aprox. 3,1 GB"}] }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Estudio comprobará y preparará el modelo al abrirse. Podrás ver el progreso y reintentar si falla." }
        Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: "Dispositivo de transcripción" }
        Widgets.Choice { themeWindow: stepRoot.windowContext; setupBackend: stepRoot.setupBackend; setting: "device"; model: stepRoot.windowContext.form.devices; selected: stepRoot.windowContext.form.device }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Automático utiliza un acelerador preparado o CPU. Vulkan se selecciona expresamente." }
        Widgets.AdvancedOptions { themeWindow: stepRoot.windowContext;
            description: "Ubicación de los modelos Whisper"
            Shared.Body { themeWindow: stepRoot.windowContext; Layout.fillWidth: true; text: stepRoot.windowContext.form.modelLocation || "Carpeta de datos de Estudio" }
            RowLayout {
                Layout.fillWidth: true
                Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Elegir carpeta"; enabled: !stepRoot.windowContext.form.existing; onClicked: stepRoot.setupBackend.chooseModelLocation(false) }
                Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Restablecer"; subtle: true; enabled: !stepRoot.windowContext.form.existing && !!stepRoot.windowContext.form.modelLocation; onClicked: stepRoot.setupBackend.chooseModelLocation(true) }
            }
            Widgets.Hint { themeWindow: stepRoot.windowContext; text: stepRoot.windowContext.form.existing ? "Para trasladar modelos existentes, usa Ajustes." : "Se creará una caché privada al preparar el modelo. No se modificarán otras cachés." }
        }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext; Layout.fillWidth: true
        RowLayout { Layout.fillWidth: true; Shared.Section { themeWindow: stepRoot.windowContext; symbol: "cpu"; label: "Aceleración de hardware"; Layout.fillWidth: true } Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Comprobar hardware"; onClicked: stepRoot.setupBackend.detectHardware() } }
        Shared.SkeletonBlock { themeWindow: stepRoot.windowContext; objectName: "setupHardwareSkeleton"; lines: 3; visible: stepRoot.windowContext.form.workerKind === "hardware" && !stepRoot.windowContext.form.hardwareChecked }
        Widgets.Hint { themeWindow: stepRoot.windowContext; visible: !(stepRoot.windowContext.form.workerKind === "hardware" && !stepRoot.windowContext.form.hardwareChecked); text: stepRoot.windowContext.form.hardwareChecked ? "GPU detectadas: "+(stepRoot.windowContext.form.vendors.length ? stepRoot.windowContext.form.vendors.join(", ").toUpperCase() : "ninguna compatible; CPU disponible") : "Detectando aceleradores…" }
        Repeater { model: [{key:"cuda",title:"NVIDIA · CUDA / cuDNN",help:"Bibliotecas opcionales para GPU NVIDIA.",vendor:"nvidia"},{key:"openvino",title:"Intel · OpenVINO",help:"Runtime y modelo para GPU Intel.",vendor:"intel"},{key:"vulkan",title:"AMD / Intel · Vulkan",help:stepRoot.windowContext.form.vulkanText,vendor:"amd"}]
            ColumnLayout { required property var modelData; Layout.fillWidth: true; spacing: 5; visible: !(stepRoot.windowContext.form.workerKind === "hardware" && !stepRoot.windowContext.form.hardwareChecked)
                Widgets.Rule { themeWindow: stepRoot.windowContext;}
                RowLayout { Layout.fillWidth: true
                    ColumnLayout { Layout.fillWidth: true; Widgets.FieldLabel { themeWindow: stepRoot.windowContext; text: modelData.title } Widgets.Hint { themeWindow: stepRoot.windowContext; text: modelData.help || "GPU integrada o dedicada." } }
                    Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Preparar"; enabled: stepRoot.windowContext.form.hardwareChecked && (modelData.key==="vulkan" ? stepRoot.windowContext.form.vulkanAvailable && (stepRoot.windowContext.form.vendors.indexOf("amd")>=0 || stepRoot.windowContext.form.vendors.indexOf("intel")>=0) : stepRoot.windowContext.form.vendors.indexOf(modelData.vendor)>=0); onClicked: stepRoot.windowContext.requestAcceleration(modelData.key) }
                }
            }
        }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Las descargas opcionales pueden ocupar varios GB. Puedes prepararlas más adelante desde Ajustes." }
    }
}
