import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import ".." as Desktop
import "../widgets" as Widgets

ColumnLayout {
    id: prefs
    objectName: "settingsPageView"
    required property var windowContext
    required property var pageBackend
    required property string headingFont
    required property string buttonFont
    required property var pageScroll
    spacing: prefs.windowContext.cardSpacing
    property bool loaded: false
    property alias cardPreview: mainSkyOptions
    property var options: [{label:"Sin proveedor de resúmenes",provider:"claude",mode:"account"},{label:"ChatGPT · cuenta",provider:"chatgpt",mode:"account"},{label:"Claude API",provider:"claude",mode:"api"},{label:"Gemini API",provider:"gemini",mode:"api"},{label:"Servidor compatible con OpenAI",provider:"openai",mode:"api"}]
    property var chosen: options[Math.max(0,providerPicker.currentIndex)]
    readonly property int savedProviderIndex: prefs.windowContext.cfg.provider==="chatgpt"?1:prefs.windowContext.cfg.provider==="gemini"?3:prefs.windowContext.cfg.provider==="openai"?4:prefs.windowContext.cfg.mode==="cuenta"||!prefs.windowContext.cfg.localSummaries?0:2
    readonly property bool profileDirty: loaded && (profileName.text.trim() !== (prefs.windowContext.cfg.name||"") || profileStudies.text.trim() !== (prefs.windowContext.cfg.studies||""))
    readonly property bool captureDirty: loaded && (voiceModel.currentText !== prefs.windowContext.cfg.model || devicePicker.currentValue !== prefs.windowContext.cfg.device || saveAudio.checked !== !!prefs.windowContext.cfg.saveAudio || startMargin.value !== prefs.windowContext.cfg.startMargin || breakMargin.value !== prefs.windowContext.cfg.breakMargin || endMargin.value !== prefs.windowContext.cfg.endMargin)
    readonly property bool providerDirty: loaded && (providerPicker.currentIndex !== savedProviderIndex || (providerModel.visible && providerModel.text.trim() !== selectedModel()) || (endpoint.visible && endpoint.text.trim() !== (prefs.windowContext.cfg.baseUrl||"")) || (apiKey.visible && apiKey.text.trim() !== ""))
    readonly property bool hubDirty: loaded && hubUrl.text.trim() !== (prefs.windowContext.cfg.hubUrl||"")
    function goToSection(section) {
        var target = section === "profile" ? profileCard : section === "appearance" ? appearanceCard : section === "recording" ? captureCard : section === "acceleration" ? accelerationCard : section === "ai" ? providerCard : section === "notifications" ? notificationCard : appCard
        var flick = prefs.pageScroll
        if (!target || !flick || !flick.contentItem) return
        var offset = target.mapToItem(flick.contentItem,0,0).y
        flick.contentY = Math.max(0, Math.min(offset-8, Math.max(0,flick.contentHeight-flick.height)))
    }
    function selectedModel() {
        return chosen.provider==="chatgpt" ? prefs.windowContext.cfg.chatModel||"" : chosen.provider==="claude" ? prefs.windowContext.cfg.claudeModel||"" : chosen.provider==="gemini" ? prefs.windowContext.cfg.geminiModel||"" : prefs.windowContext.cfg.openaiModel||""
    }
    function initializeFields() {
        if (!prefs.windowContext.cfg.devices) return
        profileName.text=prefs.windowContext.cfg.name||""; profileStudies.text=prefs.windowContext.cfg.studies||""
        voiceModel.currentIndex=Math.max(0,prefs.windowContext.idx(voiceModel.model,prefs.windowContext.cfg.model))
        devicePicker.currentIndex=Math.max(0,prefs.windowContext.idx(prefs.windowContext.cfg.devices,prefs.windowContext.cfg.device,"value"))
        saveAudio.checked=!!prefs.windowContext.cfg.saveAudio
        startMargin.value=prefs.windowContext.cfg.startMargin; breakMargin.value=prefs.windowContext.cfg.breakMargin; endMargin.value=prefs.windowContext.cfg.endMargin
        providerPicker.currentIndex=savedProviderIndex
        providerModel.text=selectedModel(); endpoint.text=prefs.windowContext.cfg.baseUrl||""; hubUrl.text=prefs.windowContext.cfg.hubUrl||""
        loaded=true
    }
    Component.onCompleted: initializeFields()
    Connections {
        target: prefs.pageBackend
        function onSettingsChanged() { if (!prefs.loaded) prefs.initializeFields() }
        function onMessage(message, error) {
            if (error) return
            if (message === "Perfil guardado.") {
                profileName.text=prefs.windowContext.cfg.name||""; profileStudies.text=prefs.windowContext.cfg.studies||""
                profileNotice.saved(message)
            } else if (message.indexOf("Ajustes guardados.") === 0) {
                voiceModel.currentIndex=Math.max(0,prefs.windowContext.idx(voiceModel.model,prefs.windowContext.cfg.model))
                devicePicker.currentIndex=Math.max(0,prefs.windowContext.idx(prefs.windowContext.cfg.devices,prefs.windowContext.cfg.device,"value"))
                saveAudio.checked=!!prefs.windowContext.cfg.saveAudio
                startMargin.value=prefs.windowContext.cfg.startMargin; breakMargin.value=prefs.windowContext.cfg.breakMargin; endMargin.value=prefs.windowContext.cfg.endMargin
                captureNotice.saved(message)
            } else if (message === "Proveedor guardado.") {
                providerPicker.currentIndex=prefs.savedProviderIndex
                providerModel.text=prefs.selectedModel(); endpoint.text=prefs.windowContext.cfg.baseUrl||""; apiKey.text=""
                providerNotice.saved(message)
            } else if (message === "Enlace guardado.") {
                hubUrl.text=prefs.windowContext.cfg.hubUrl||""; hubNotice.saved(message)
            }
        }
    }
    Widgets.PageTitle { themeWindow: prefs.windowContext; headingFont: prefs.headingFont; label: "Ajustes"; description: "Personaliza Estudio sin salir de la aplicación."
        backVisible: !!prefs.windowContext.contextOrigin; backEnabled: !prefs.windowContext.contextOrigin || !prefs.windowContext.contextOrigin.classId || !prefs.pageBackend.busy
        backLabel: prefs.windowContext.contextOrigin ? "Volver a " + prefs.windowContext.contextOrigin.page.toLowerCase() : "Volver"; onBackRequested: prefs.windowContext.backFromContext() }
    Flow {
        Layout.fillWidth: true; spacing: 7
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Perfil"; onClicked: prefs.goToSection("profile") }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Apariencia"; onClicked: prefs.goToSection("appearance") }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Grabación"; onClicked: prefs.goToSection("recording") }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Aceleración"; onClicked: prefs.goToSection("acceleration") }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Proveedores de IA"; onClicked: prefs.goToSection("ai") }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Aplicación"; onClicked: prefs.goToSection("app") }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Notificaciones"; onClicked: prefs.goToSection("notifications") }
    }
    Widgets.Card { themeWindow: prefs.windowContext; id: profileCard
        objectName: "profileSettingsCard"
        pendingChanges: prefs.profileDirty
        Layout.fillWidth: true
        Shared.Section { themeWindow: prefs.windowContext; symbol: "settings"; label: "Perfil" }
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            Widgets.Avatar { themeWindow: prefs.windowContext; size: 64; Layout.preferredWidth: 64; Layout.preferredHeight: 64 }
            ColumnLayout { Layout.fillWidth: true
                Shared.Body { themeWindow: prefs.windowContext; text: "Foto de perfil"; font.weight: Font.DemiBold }
                Shared.Small { themeWindow: prefs.windowContext; text: "Se conserva en este equipo." }
                RowLayout {
                    Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Elegir foto"; enabled: !prefs.pageBackend.busy; onClicked: prefs.pageBackend.chooseAvatar() }
                    Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Quitar foto"; enabled: !prefs.pageBackend.busy && !!prefs.windowContext.cfg.avatarUrl; onClicked: prefs.pageBackend.removeAvatar() }
                }
            }
        }
        Shared.Body { themeWindow: prefs.windowContext; text: "Nombre"; font.weight: Font.DemiBold }
        Shared.JField { themeWindow: prefs.windowContext; id: profileName; objectName: "profileNameField"; placeholderText: "Tu nombre"; Layout.fillWidth: true; enabled: prefs.windowContext.canEdit }
        Shared.Body { themeWindow: prefs.windowContext; text: "Estudios"; font.weight: Font.DemiBold }
        Shared.JField { themeWindow: prefs.windowContext; id: profileStudies; objectName: "profileStudiesField"; placeholderText: "Grado, curso…"; Layout.fillWidth: true; enabled: prefs.windowContext.canEdit }
        Widgets.SaveNotice { themeWindow: prefs.windowContext; id: profileNotice; objectName: "profileSaveNotice"; pending: prefs.profileDirty }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; objectName: "saveProfileButton"; text: "Guardar perfil"; primary: prefs.profileDirty; enabled: prefs.windowContext.canEdit && prefs.profileDirty; onClicked: prefs.pageBackend.saveProfile(profileName.text,profileStudies.text) }
    }
    Widgets.Card { themeWindow: prefs.windowContext; id: appearanceCard
        objectName: "mainAppearanceCard"
        Layout.fillWidth: true
        Shared.Section { themeWindow: prefs.windowContext; symbol: "sun"; label: "Apariencia"; caption: prefs.windowContext.darkTheme ? "Oscuro" : "Claro" }
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            ColumnLayout { Layout.fillWidth: true
                Shared.Body { themeWindow: prefs.windowContext; text: "Tema de la aplicación"; font.weight: Font.DemiBold }
                Shared.JCombo { themeWindow: prefs.windowContext; Layout.fillWidth: true; model: [{label:"Según el cielo",value:"sky"},{label:"Según el sistema",value:"system"},{label:"Claro",value:"light"},{label:"Oscuro",value:"dark"}]; textRole:"label"; valueRole:"value"; currentIndex: Math.max(0,prefs.windowContext.idx(model,prefs.windowContext.dash.appearance.theme,"value")); enabled: !prefs.pageBackend.busy; onActivated: prefs.pageBackend.setAppearance(currentValue,prefs.windowContext.dash.appearance.accent) }
            }
            ColumnLayout { Layout.fillWidth: true
                Shared.Body { themeWindow: prefs.windowContext; text: "Color de acento"; font.weight: Font.DemiBold }
                Shared.JCombo { themeWindow: prefs.windowContext; id: accentPicker
                    objectName: "accentPicker"
                    Layout.fillWidth: true
                    model: [{label:prefs.windowContext.theme.systemAccentAvailable ? "Según el sistema" : "Según el sistema (no disponible)",value:"system"},{label:"Azul Jornada",value:"jornada"},{label:"Según el cielo",value:"solar"}]
                    disabledIndexes: prefs.windowContext.theme.systemAccentAvailable ? [] : [0]
                    textRole:"label"; valueRole:"value"
                    currentIndex: Math.max(0,prefs.windowContext.idx(model,prefs.windowContext.dash.appearance.accent,"value"))
                    enabled: !prefs.pageBackend.busy
                    onActivated: function(index) {
                        if (!optionAvailable(index)) {
                            currentIndex = Qt.binding(function() { return Math.max(0,prefs.windowContext.idx(accentPicker.model,prefs.windowContext.dash.appearance.accent,"value")) })
                            return
                        }
                        prefs.pageBackend.setAppearance(prefs.windowContext.dash.appearance.theme,currentValue)
                    }
                }
            }
            Rectangle { width: 40; height: 40; radius: 11; color: prefs.windowContext.accent; border.color: prefs.windowContext.inputBorder; Layout.alignment: Qt.AlignBottom }
        }
        Shared.Small { themeWindow: prefs.windowContext; text: "Puedes dejar que Estudio adapte tanto el tema como el color de acento al cielo, o fijarlos manualmente."; Layout.fillWidth: true }
        Shared.Small { themeWindow: prefs.windowContext; objectName: "systemAccentNotice"
            visible: !prefs.windowContext.theme.systemAccentAvailable
            text: "No se puede obtener el color de acento de tu sistema." + (prefs.windowContext.dash.appearance.accent === "system" ? " Se utiliza temporalmente el acento según el cielo." : "")
            Layout.fillWidth: true
        }
        Widgets.Separator { themeWindow: prefs.windowContext }
        Desktop.SkyPreferences {
            id: mainSkyOptions
            objectName: "mainSkyPreferences"; Layout.fillWidth: true
            prefs: prefs.windowContext.dash.appearance; colors: prefs.windowContext.theme; skyState: prefs.windowContext.dash.sky
            active: prefs.windowContext.visible && prefs.windowContext.visibility !== Window.Minimized
            enabled: !prefs.pageBackend.busy
            onPreferenceChanged: function(key,value) { prefs.pageBackend.setSkyPreference(key,value) }
        }
        Widgets.Separator { themeWindow: prefs.windowContext }
        Shared.Body { themeWindow: prefs.windowContext; text: "Panel de estado lateral"; font.weight: Font.DemiBold }
        Shared.JCombo { themeWindow: prefs.windowContext; objectName: "statusPanelPicker"
            Layout.fillWidth: true
            model: [{label:"Widget de estado rápido (predeterminado)",value:"quick"},{label:"Panel compacto",value:"compact"}]
            textRole: "label"; valueRole: "value"
            currentIndex: prefs.windowContext.quickStatusPanel ? 0 : 1
            enabled: !prefs.pageBackend.busy
            onActivated: prefs.pageBackend.setStatusPanel(currentValue)
        }
        Shared.Small { themeWindow: prefs.windowContext; text: "El widget completo incluye la próxima clase, información del motor y acciones contextuales. El compacto conserva solo el estado y la acción principal."; Layout.fillWidth: true }

    }
    Widgets.Card { themeWindow: prefs.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: prefs.windowContext; symbol: "sun"; label: "Cielo de Jornada"; caption: prefs.windowContext.dash.sky.phase }
        Shared.Body { themeWindow: prefs.windowContext; text: "Ubicación de referencia"; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            Shared.JCombo { themeWindow: prefs.windowContext; id: skyCity; Layout.fillWidth: true; model: prefs.windowContext.dash.sky.cities; textRole: "label"; valueRole: "value"; currentIndex: Math.max(0,prefs.windowContext.idx(prefs.windowContext.dash.sky.cities,prefs.windowContext.dash.sky.city,"value")); enabled: !prefs.pageBackend.busy; onActivated: prefs.pageBackend.setSkyCity(currentValue) }
            Widgets.Pill { themeWindow: prefs.windowContext; label: prefs.windowContext.dash.sky.place; tint: prefs.windowContext.blue }
        }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; objectName: "requestIpLocationButton"; text: "Detectar ubicación por IP"; enabled: !prefs.pageBackend.busy; onClicked: prefs.windowContext.requestIpLocation() }
        Shared.Small { themeWindow: prefs.windowContext; text: "El cielo se calcula con la posición solar y el instante real, incluido el cambio de hora. Puedes usar una ciudad, tu zona horaria o consultar una ubicación aproximada por IP. No se utiliza GPS."; Layout.fillWidth: true }
    }
    Widgets.Card { themeWindow: prefs.windowContext; id: captureCard
        objectName: "captureSettingsCard"
        pendingChanges: prefs.captureDirty
        Layout.fillWidth: true
        Shared.Section { themeWindow: prefs.windowContext; symbol: "mic"; label: "Grabación y transcripción" }
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            ColumnLayout { Layout.fillWidth: true; Shared.Body { themeWindow: prefs.windowContext; text: "Modelo Whisper" } Shared.JCombo { themeWindow: prefs.windowContext; id: voiceModel; model: ["auto","small","medium","large-v3-turbo","large-v3"]; Layout.fillWidth: true; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading } }
            ColumnLayout { Layout.fillWidth: true; Shared.Body { themeWindow: prefs.windowContext; text: "Dispositivo" } Shared.JCombo { themeWindow: prefs.windowContext; id: devicePicker; model: prefs.windowContext.cfg.devices||[]; textRole: "label"; valueRole: "value"; Layout.fillWidth: true; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading } }
        }
        Shared.JCheck { themeWindow: prefs.windowContext; id: saveAudio; text: "Guardar también el archivo de audio"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading }
        Widgets.Separator { themeWindow: prefs.windowContext }
        Shared.JCheck { themeWindow: prefs.windowContext; text: "Solicitar escucha automática al abrir Estudio"; checked: prefs.windowContext.dash.appearance.autoStart; enabled: !prefs.pageBackend.busy && (prefs.windowContext.dash.schedule.length>0 || prefs.windowContext.dash.appearance.autoStart); onClicked: {prefs.pageBackend.setAutoStart(checked)} }
        Shared.Small { themeWindow: prefs.windowContext; text: (prefs.windowContext.dash.schedule.length ? "" : "Añade una franja al horario para habilitar esta opción. ")+"La escucha se activa al abrir Estudio, no al iniciar sesión en Windows o Linux. Fuera de las franjas no guarda clases."; Layout.fillWidth: true }
        Shared.Body { themeWindow: prefs.windowContext; text: "Márgenes de grabación automática (minutos)"; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            Widgets.MarginTile { themeWindow: prefs.windowContext; id: startMargin; objectName: "startMargin"; label: "Antes de clase"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading }
            Widgets.MarginTile { themeWindow: prefs.windowContext; id: breakMargin; objectName: "breakMargin"; label: "Descanso"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading }
            Widgets.MarginTile { themeWindow: prefs.windowContext; id: endMargin; objectName: "endMargin"; label: "Después de clase"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading }
        }
        Shared.Small { themeWindow: prefs.windowContext; text: "Los cambios de modelo y dispositivo se aplican al reiniciar Estudio."; Layout.fillWidth: true }
        Widgets.SaveNotice { themeWindow: prefs.windowContext; id: captureNotice; objectName: "captureSaveNotice"; pending: prefs.captureDirty }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; objectName: "saveCaptureButton"; text: "Guardar ajustes de grabación"; primary: prefs.captureDirty; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading && prefs.captureDirty && devicePicker.currentIndex>=0; onClicked: prefs.pageBackend.saveRecordingSettings(voiceModel.currentText,devicePicker.currentValue,saveAudio.checked,startMargin.value,breakMargin.value,endMargin.value) }
        Widgets.AdvancedOptions { themeWindow: prefs.windowContext; objectName: "modelStorageAdvanced"
            description: "Modelos descargados y almacenamiento"
            property var storage: prefs.windowContext.cfg.storage || ({})
            Shared.Body { themeWindow: prefs.windowContext; text: "Modelos Faster Whisper (CPU / CUDA)"; font.weight: Font.DemiBold; Layout.fillWidth: true }
            Shared.Small { themeWindow: prefs.windowContext; text: prefs.windowContext.cfg.storage ? (prefs.windowContext.cfg.storage.error || prefs.windowContext.cfg.storage.path || "") : ""; Layout.fillWidth: true }
            Shared.Small { themeWindow: prefs.windowContext; text: prefs.windowContext.cfg.storage && prefs.windowContext.cfg.storage.totalSize ? "Espacio total en esta caché: " + prefs.windowContext.cfg.storage.totalSize : ""; Layout.fillWidth: true }
            Shared.Small { themeWindow: prefs.windowContext; text: "Caché propia de Faster Whisper. La caché global de Hugging Face no se modifica."; Layout.fillWidth: true }
            Repeater {
                model: prefs.windowContext.cfg.storage ? (prefs.windowContext.cfg.storage.models || []) : []
                Rectangle {
                    required property var modelData
                    Layout.fillWidth: true; radius: 9; color: prefs.windowContext.surface; implicitHeight: modelRow.implicitHeight+16
                    RowLayout {
                        id: modelRow; anchors.fill: parent; anchors.margins: 8
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 3
                            Shared.Body { themeWindow: prefs.windowContext; text: modelData.repo; Layout.fillWidth: true }
                            Shared.Small { themeWindow: prefs.windowContext; text: modelData.size + (modelData.complete ? " · Disponible" : " · Incompleto") + (modelData.protected ? " · Protegido" : ""); Layout.fillWidth: true }
                        }
                        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Eliminar"; danger: true; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading && !modelData.protected; onClicked: { prefs.windowContext.requestModelDeletion(modelData.repo) } }
                    }
                }
            }
            Shared.Small { themeWindow: prefs.windowContext; visible: !prefs.windowContext.cfg.storage || !(prefs.windowContext.cfg.storage.models || []).length; text: "No se han detectado modelos en esta ubicación."; Layout.fillWidth: true }
            RowLayout {
                Layout.fillWidth: true
                Shared.JCombo { themeWindow: prefs.windowContext; id: storageModelPicker; model: ["tiny","base","small","medium","large-v3-turbo","large-v3"]; Layout.fillWidth: true; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading }
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Descargar"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading; onClicked: { prefs.windowContext.requestModelDownload(storageModelPicker.currentText) } }
            }
            Shared.Small { themeWindow: prefs.windowContext; visible: !!prefs.pageBackend.accelerationProgress; text: prefs.pageBackend.accelerationProgress; Layout.fillWidth: true }
            RowLayout {
                Layout.fillWidth: true
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Cambiar ubicación"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading; onClicked: prefs.pageBackend.chooseModelStorage() }
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Predeterminada"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading && !!(prefs.windowContext.cfg.storage && prefs.windowContext.cfg.storage.parent); onClicked: prefs.pageBackend.resetModelStorage() }
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Actualizar"; enabled: !prefs.pageBackend.busy; onClicked: prefs.pageBackend.refreshModelStorage() }
            }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Limpiar descargas incompletas"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading; onClicked: prefs.windowContext.requestIncompleteModelCleanup() }
            RowLayout {
                Layout.fillWidth: true
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Importar modelos existentes"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading; onClicked: prefs.windowContext.requestModelImport() }
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Copiar y cambiar ubicación"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading; onClicked: prefs.windowContext.requestModelMigration() }
            }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Limpiar archivos compartidos huérfanos"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading; onClicked: prefs.windowContext.requestBlobCleanup() }
            Shared.Small { themeWindow: prefs.windowContext; text: "Cambiar de ubicación conserva los archivos anteriores. La copia importa modelos completos compatibles sin sobrescribir. Reinicia Estudio para utilizar la nueva carpeta."; Layout.fillWidth: true }
            Widgets.Separator { themeWindow: prefs.windowContext }
            Shared.Body { themeWindow: prefs.windowContext; text: "Modelos Vulkan y OpenVINO"; font.weight: Font.DemiBold }
            Shared.Small { themeWindow: prefs.windowContext; text: "Los motores, bibliotecas y modelos manuales se conservan. Cambia a CPU y reinicia para liberar un modelo protegido."; Layout.fillWidth: true }
            Shared.Small { themeWindow: prefs.windowContext; visible: !!(prefs.windowContext.cfg.storage && prefs.windowContext.cfg.storage.acceleratorError); text: prefs.windowContext.cfg.storage ? prefs.windowContext.cfg.storage.acceleratorError || "" : ""; Layout.fillWidth: true }
            Repeater {
                model: prefs.windowContext.cfg.storage ? (prefs.windowContext.cfg.storage.accelerators || []) : []
                RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 3
                        Shared.Body { themeWindow: prefs.windowContext; text: modelData.engine + " · " + modelData.name; Layout.fillWidth: true }
                        Shared.Small { themeWindow: prefs.windowContext; text: modelData.size + (modelData.complete ? " · Disponible" : " · Incompleto") + (modelData.protected ? " · Protegido" : ""); Layout.fillWidth: true }
                    }
                    Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Eliminar"; danger: true; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading && !modelData.protected; onClicked: { prefs.windowContext.requestAcceleratorDeletion(modelData.id, modelData.name) } }
                }
            }
            Shared.Small { themeWindow: prefs.windowContext; visible: !prefs.windowContext.cfg.storage || !(prefs.windowContext.cfg.storage.accelerators || []).length; text: "No se han detectado modelos de aceleración administrados."; Layout.fillWidth: true }
        }
    }
    Widgets.Card { themeWindow: prefs.windowContext; id: accelerationCard
        objectName: "accelerationCard"
        Layout.fillWidth: true
        property var hardware: prefs.windowContext.cfg.hardware || ({})
        property var nvidia: accelerationCard.hardware.nvidia || ({})
        property var intel: accelerationCard.hardware.intel || ({})
        property var vulkan: accelerationCard.hardware.vulkan || ({})
        property var vendors: accelerationCard.hardware.vendors || []
        Shared.Section { themeWindow: prefs.windowContext; symbol: "cpu"; label: "Aceleración de hardware" }
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                Shared.Body { themeWindow: prefs.windowContext; text: "Modelo y dispositivo en uso"; font.weight: Font.DemiBold }
                Shared.Small { themeWindow: prefs.windowContext; text: prefs.windowContext.rec.loading ? prefs.windowContext.preparationLabel : prefs.windowContext.rec.modelReady ? prefs.windowContext.rec.modelDescription || "Modelo preparado" : "Modelo no disponible"; Layout.fillWidth: true }
            }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Comprobar hardware"; enabled: !prefs.pageBackend.busy; onClicked: prefs.pageBackend.refreshAcceleration() }
        }
        Shared.Small { themeWindow: prefs.windowContext; text: accelerationCard.hardware.error || (accelerationCard.vendors.length ? "GPU detectadas: " + accelerationCard.vendors.map(function(v) { return v === "amd" ? "AMD" : v === "intel" ? "Intel" : "NVIDIA" }).join(" · ") : "No se han detectado GPU NVIDIA, Intel o AMD. Puedes utilizar la CPU."); Layout.fillWidth: true }
        Shared.Small { themeWindow: prefs.windowContext; text: "Automático utiliza CUDA si sus bibliotecas están disponibles, después OpenVINO si está preparado y, en caso contrario, CPU. Vulkan se selecciona explícitamente. Instalar recursos no cambia tus ajustes. La compatibilidad real depende del controlador y de la memoria disponible."; Layout.fillWidth: true }
        Widgets.Separator { themeWindow: prefs.windowContext }
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                Shared.Body { themeWindow: prefs.windowContext; text: "NVIDIA · CUDA 12 / cuDNN 9"; font.weight: Font.DemiBold }
                Shared.Small { themeWindow: prefs.windowContext; text: accelerationCard.nvidia.detected ? accelerationCard.nvidia.text || "" : "No se ha detectado una GPU NVIDIA."; Layout.fillWidth: true }
            }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; objectName: "installNvidiaButton"; text: "Instalar aceleración NVIDIA"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading && !!accelerationCard.nvidia.canInstall; onClicked: prefs.windowContext.requestCudaInstall() }
        }
        Widgets.Separator { themeWindow: prefs.windowContext }
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                Shared.Body { themeWindow: prefs.windowContext; text: "Intel · OpenVINO"; font.weight: Font.DemiBold }
                Shared.Small { themeWindow: prefs.windowContext; text: accelerationCard.intel.detected ? accelerationCard.intel.text || "" : "No se ha detectado una GPU Intel."; Layout.fillWidth: true }
            }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; objectName: "installIntelButton"; text: "Instalar aceleración Intel"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading && !!accelerationCard.intel.canInstall; onClicked: prefs.windowContext.requestIntelInstall() }
        }
        Widgets.Separator { themeWindow: prefs.windowContext }
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                Shared.Body { themeWindow: prefs.windowContext; text: "AMD / Intel · Vulkan"; font.weight: Font.DemiBold }
                Shared.Small { themeWindow: prefs.windowContext; text: "GPU integradas y dedicadas · Experimental · Requiere Vulkan 1.2 o superior."; Layout.fillWidth: true }
                Shared.Small { themeWindow: prefs.windowContext; text: accelerationCard.vulkan.detected ? accelerationCard.vulkan.text || "" : "No se ha detectado una GPU AMD o Intel."; Layout.fillWidth: true }
            }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; objectName: "installVulkanButton"; text: "Preparar aceleración Vulkan"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading && !!accelerationCard.vulkan.canInstall; onClicked: prefs.windowContext.requestVulkanInstall() }
        }
        Shared.Small { themeWindow: prefs.windowContext; visible: prefs.pageBackend.accelerationProgress !== ""; text: prefs.pageBackend.accelerationProgress; Layout.fillWidth: true }
    }
    Widgets.Card { themeWindow: prefs.windowContext; id: providerCard
        objectName: "providerSettingsCard"
        pendingChanges: prefs.providerDirty || prefs.hubDirty
        Layout.fillWidth: true
        Shared.Section { themeWindow: prefs.windowContext; symbol: "doc"; label: "Resúmenes e inteligencia artificial"; caption: prefs.windowContext.cfg.localSummaries?"Configurado":"Sin resúmenes locales" }
        Widgets.AutoSummaryControl { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend }
        Widgets.Separator { themeWindow: prefs.windowContext }
        Shared.Body { themeWindow: prefs.windowContext; text: "Proveedor" }
        Shared.JCombo { themeWindow: prefs.windowContext; id: providerPicker; Layout.fillWidth: true; model: prefs.options; textRole: "label"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.summaryRunning; onActivated: {providerModel.text=prefs.selectedModel();apiKey.text=""} }
        Shared.Small { themeWindow: prefs.windowContext; text: "El audio permanece en tu ordenador. Para generar resúmenes, se envía la transcripción al proveedor elegido."; Layout.fillWidth: true }
        Rectangle {
            visible: prefs.chosen.provider==="chatgpt"; Layout.fillWidth: true; implicitHeight: chatBox.implicitHeight+24; color: prefs.windowContext.paper; radius: 12
            ColumnLayout {
                id: chatBox; anchors.fill: parent; anchors.margins: 12; spacing: 9
                RowLayout {
                    Shared.Body { themeWindow: prefs.windowContext; text: "Cuenta de ChatGPT"; font.weight: Font.Bold; Layout.fillWidth: true }
                    Widgets.Pill { themeWindow: prefs.windowContext; label: prefs.windowContext.cfg.chat&&prefs.windowContext.cfg.chat.connected?"Conectada":"No conectada"; tint: prefs.windowContext.cfg.chat&&prefs.windowContext.cfg.chat.connected?"#16834D":"#54657B" }
                }
                Shared.JCombo { themeWindow: prefs.windowContext; id: accounts; Layout.fillWidth: true; model: prefs.windowContext.cfg.chat?prefs.windowContext.cfg.chat.accounts:[]; textRole: "label"; valueRole: "id"; currentIndex: prefs.windowContext.cfg.chat?prefs.windowContext.idx(prefs.windowContext.cfg.chat.accounts,prefs.windowContext.cfg.chat.active,"id"):-1; enabled: prefs.windowContext.canEdit && !prefs.pageBackend.summarizing; onActivated: prefs.pageBackend.chatAction("select",currentValue) }
                RowLayout {
                    Layout.fillWidth: true
                    Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Conectar cuenta"; enabled: prefs.windowContext.canEdit && !prefs.pageBackend.summarizing; onClicked: prefs.pageBackend.chatAction("connect","") }
                    Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Reautorizar"; enabled: prefs.windowContext.canEdit && !prefs.pageBackend.summarizing && !!(prefs.windowContext.cfg.chat&&prefs.windowContext.cfg.chat.active); onClicked: prefs.pageBackend.chatAction("connect",prefs.windowContext.cfg.chat.active) }
                    Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Desconectar"; danger: true; enabled: prefs.windowContext.canEdit && !prefs.pageBackend.summarizing && !!(prefs.windowContext.cfg.chat&&prefs.windowContext.cfg.chat.active); onClicked: prefs.windowContext.requestChatDisconnect() }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Shared.JCombo { themeWindow: prefs.windowContext; id: chatModels; enabled: prefs.windowContext.canEdit && !prefs.windowContext.summaryRunning; Layout.fillWidth: true; model: prefs.windowContext.cfg.chatModels||[]; textRole: "name"; valueRole: "id"; currentIndex: prefs.windowContext.idx(prefs.windowContext.cfg.chatModels||[],providerModel.text,"id"); onActivated: providerModel.text=currentValue }
                    Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Consultar modelos"; enabled: prefs.windowContext.canEdit && !!(prefs.windowContext.cfg.chat&&prefs.windowContext.cfg.chat.connected); onClicked: prefs.pageBackend.chatAction("models","") }
                }
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Reanudar uso"; visible: !!(prefs.windowContext.cfg.chat&&prefs.windowContext.cfg.chat.paused); enabled: prefs.windowContext.canEdit; onClicked: prefs.pageBackend.chatAction("resume","") }
                Shared.Small { themeWindow: prefs.windowContext; text: "La autorización se realiza en tu navegador. No se muestran ni se copian tokens en la interfaz."; Layout.fillWidth: true }
            }
        }
        Shared.Body { themeWindow: prefs.windowContext; text: "Modelo"; visible: prefs.chosen.provider!=="claude" || prefs.chosen.mode==="api" }
        Shared.JField { themeWindow: prefs.windowContext; id: providerModel; enabled: prefs.windowContext.canEdit && !prefs.windowContext.summaryRunning; visible: prefs.chosen.provider!=="claude" || prefs.chosen.mode==="api"; placeholderText: "Identificador del modelo"; Layout.fillWidth: true }
        Shared.Body { themeWindow: prefs.windowContext; text: "URL base"; visible: prefs.chosen.provider==="openai" }
        Shared.JField { themeWindow: prefs.windowContext; id: endpoint; enabled: prefs.windowContext.canEdit && !prefs.windowContext.summaryRunning; visible: prefs.chosen.provider==="openai"; placeholderText: "https://…/v1"; Layout.fillWidth: true }
        Shared.Body { themeWindow: prefs.windowContext; text: "Clave API (opcional si ya está guardada)"; visible: prefs.chosen.mode==="api" }
        Shared.JField { themeWindow: prefs.windowContext; id: apiKey; enabled: prefs.windowContext.canEdit && !prefs.windowContext.summaryRunning; echoMode: TextInput.Password; visible: prefs.chosen.mode==="api"; placeholderText: "Dejar vacío para conservar la clave"; Layout.fillWidth: true }
        Widgets.SaveNotice { themeWindow: prefs.windowContext; id: providerNotice; objectName: "providerSaveNotice"; pending: prefs.providerDirty }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; objectName: "saveProviderButton"; text: "Guardar ajustes de proveedor"; primary: prefs.providerDirty; enabled: prefs.windowContext.canEdit && !prefs.windowContext.summaryRunning && prefs.providerDirty; onClicked: prefs.pageBackend.saveProvider(prefs.chosen.provider,prefs.chosen.mode,providerModel.text,endpoint.text,apiKey.text) }
        Widgets.Separator { themeWindow: prefs.windowContext }
        Widgets.AdvancedOptions { themeWindow: prefs.windowContext; objectName: "aiAdvancedOptions"
            description: "Integraciones externas y Claude Desktop" + (prefs.hubDirty ? " · Cambios sin guardar" : "")
            Widgets.DesktopSwitch { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend; objectName: "mcpIntegrationSwitch"
                text: "Integración MCP con Claude Desktop"
                preference: "mcp"
                checked: !!(prefs.windowContext.cfg.mcp && prefs.windowContext.cfg.mcp.registered)
                enabled: prefs.windowContext.canEdit && !!(prefs.windowContext.cfg.mcp && !prefs.windowContext.cfg.mcp.isolated && !prefs.windowContext.cfg.mcp.invalid && (prefs.windowContext.cfg.mcp.available || prefs.windowContext.cfg.mcp.registered))
            }
            Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; text: prefs.windowContext.cfg.mcp && prefs.windowContext.cfg.mcp.isolated ? "No disponible en instancias aisladas." : prefs.windowContext.cfg.mcp && prefs.windowContext.cfg.mcp.invalid ? "Configuración de Claude no válida. No se modificará." : prefs.windowContext.cfg.mcp && !prefs.windowContext.cfg.mcp.available ? "Claude Desktop no detectado." : "Permite consultar los recursos de Estudio desde Claude Desktop. No es necesario para los resúmenes. Reinicia Claude tras cambiarlo." }
            Shared.Body { themeWindow: prefs.windowContext; text: "Panel externo de Claude (opcional)"; font.weight: Font.DemiBold }
            RowLayout {
                Shared.JField { themeWindow: prefs.windowContext; id: hubUrl; placeholderText: "https://…"; Layout.fillWidth: true; enabled: prefs.windowContext.canEdit }
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; objectName: "saveHubButton"; text: "Guardar enlace"; primary: prefs.hubDirty; enabled: prefs.windowContext.canEdit && prefs.hubDirty; onClicked: prefs.pageBackend.saveHubUrl(hubUrl.text) }
                Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Abrir"; enabled: !!prefs.windowContext.cfg.hubUrl; onClicked: Qt.openUrlExternally(prefs.windowContext.cfg.hubUrl) }
            }
            Widgets.SaveNotice { themeWindow: prefs.windowContext; id: hubNotice; objectName: "hubSaveNotice"; pending: prefs.hubDirty }
        }
    }
    Widgets.Card { themeWindow: prefs.windowContext; id: appCard
        Layout.fillWidth: true
        Shared.Section { themeWindow: prefs.windowContext; symbol: "settings"; label: "Aplicación"; caption: "Qt Quick" }
        Shared.Body { themeWindow: prefs.windowContext; text: "Al cerrar la ventana"; font.weight: Font.DemiBold }
        Shared.JCombo { themeWindow: prefs.windowContext; objectName: "closeBehaviorPicker"
            Layout.fillWidth: true; textRole: "label"; valueRole: "value"
            model: [{label:"Minimizar a la bandeja",value:"tray"},{label:"Minimizar a la barra de tareas",value:"minimize"},{label:"Salir de Estudio",value:"exit"},{label:"Preguntar cada vez",value:"ask"}]
            disabledIndexes: prefs.windowContext.desktopPrefs.trayAvailable ? [] : [0]
            currentIndex: prefs.windowContext.idx(model, prefs.windowContext.desktopPrefs.close, "value")
            enabled: !prefs.pageBackend.busy
            onActivated: prefs.pageBackend.setDesktopPreference("close", currentValue)
        }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; text: prefs.windowContext.desktopPrefs.trayAvailable ? "Minimizar mantiene Estudio activo. Salir detiene la escucha y espera a la transcripción pendiente." : "Tu escritorio no ofrece bandeja. Si está seleccionada, Estudio se minimiza a la barra de tareas." }
        Widgets.Separator { themeWindow: prefs.windowContext }
        Widgets.DesktopSwitch { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend; preference: "login"; text: "Iniciar Estudio al iniciar sesión"; checked: !!prefs.windowContext.desktopPrefs.loginEnabled; enabled: !prefs.pageBackend.busy && !!prefs.windowContext.desktopPrefs.loginSupported }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; text: "El inicio con el sistema es independiente de la escucha automática. No concede permiso para grabar." }
        Shared.Body { themeWindow: prefs.windowContext; text: "Al iniciar con el sistema"; font.weight: Font.DemiBold }
        Shared.JCombo { themeWindow: prefs.windowContext; objectName: "startupBehaviorPicker"
            Layout.fillWidth: true; textRole: "label"; valueRole: "value"
            model: [{label:"Mostrar ventana",value:"window"},{label:"Iniciar en la bandeja",value:"tray"},{label:"Minimizado en la barra de tareas",value:"minimize"}]
            disabledIndexes: prefs.windowContext.desktopPrefs.trayAvailable ? [] : [1]
            currentIndex: prefs.windowContext.idx(model, prefs.windowContext.desktopPrefs.startup, "value")
            enabled: !prefs.pageBackend.busy && !!prefs.windowContext.desktopPrefs.loginEnabled
            onActivated: prefs.pageBackend.setDesktopPreference("startup", currentValue)
        }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; visible: !prefs.windowContext.desktopPrefs.loginSupported; text: prefs.windowContext.desktopPrefs.loginIsolated ? "No disponible en instancias aisladas de desarrollo: evita crear registros de inicio de prueba." : "No se puede configurar el inicio automático en este sistema." }
        Widgets.AdvancedOptions { themeWindow: prefs.windowContext; objectName: "systemAdvancedOptions"
            description: "Mantenimiento de registros de inicio y almacenamiento"
            Shared.Small { themeWindow: prefs.windowContext; text: "Retira las entradas de inicio de pruebas anteriores de Estudio. No afecta al inicio de la instalación principal."; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Limpiar entradas de prueba"; enabled: !prefs.pageBackend.busy && !!prefs.windowContext.cfg.mcp && !prefs.windowContext.cfg.mcp.isolated; onClicked: prefs.windowContext.requestStartupCleanup() }
            Widgets.Separator { themeWindow: prefs.windowContext }
            Shared.Small { themeWindow: prefs.windowContext; text: "Consulta el espacio ocupado por los datos y las cachés de esta instalación. No incluye la caché global ni ubicaciones antiguas externas."; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Consultar almacenamiento"; enabled: !prefs.pageBackend.busy; onClicked: { prefs.windowContext.requestStorageOverview() } }
        }
        Widgets.Separator { themeWindow: prefs.windowContext }
        RowLayout {
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Abrir asistente de configuración"; enabled: prefs.windowContext.canEdit && !prefs.windowContext.rec.loading; onClicked: prefs.pageBackend.requestSetup() }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Buscar actualizaciones"; enabled: !prefs.pageBackend.busy; onClicked: prefs.pageBackend.checkUpdates() }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "GitHub"; symbol: "github"; onClicked: Qt.openUrlExternally("https://github.com/ganxxhy/class-transcripter") }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Salir de Estudio"; danger: true; onClicked: prefs.windowContext.requestQuit() }
        }
    }
    Widgets.Card { themeWindow: prefs.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: prefs.windowContext; symbol: "settings"; label: "Actualizaciones" }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; objectName: "applicationBuildVersion"; visible: !!prefs.windowContext.cfg.appVersion; text: "Estudio " + (prefs.windowContext.cfg.appVersion || "") + (prefs.windowContext.cfg.stableBuild ? " · versión estable" : " · compilación de desarrollo") }
        Widgets.DesktopSwitch { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend; preference: "checkUpdates"; text: "Comprobar actualizaciones automáticamente"; checked: !!prefs.windowContext.desktopPrefs.checkUpdates; enabled: !prefs.pageBackend.busy }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; text: prefs.windowContext.cfg.stableBuild ? "Al iniciar y cada seis horas." : "Las compilaciones de desarrollo no se actualizan desde el canal estable." }
        Widgets.DesktopSwitch { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend; preference: "update"; text: "Notificar nuevas versiones"; checked: !!prefs.windowContext.desktopPrefs.categories.update; enabled: !prefs.pageBackend.busy && !!prefs.windowContext.desktopPrefs.notifications }
        Widgets.DesktopSwitch { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend; preference: "downloadUpdates"; text: "Descargar actualizaciones automáticamente"; checked: !!prefs.windowContext.desktopPrefs.downloadUpdates; enabled: !prefs.pageBackend.busy && !!prefs.windowContext.desktopPrefs.checkUpdates }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; text: "La instalación requiere confirmación y que Estudio no tenga trabajos pendientes." }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; visible: !!prefs.windowContext.desktopPrefs.updateStatus; text: prefs.windowContext.desktopPrefs.updateStatus || "" }
        Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Buscar / instalar actualización"; enabled: !prefs.pageBackend.busy; onClicked: prefs.pageBackend.checkUpdates() }
        Widgets.AdvancedOptions { themeWindow: prefs.windowContext; objectName: "updateStorageAdvanced"
            description: "Caché de instaladores y actualizaciones"
            Shared.Small { themeWindow: prefs.windowContext; text: prefs.windowContext.cfg.updateStorage ? (prefs.windowContext.cfg.updateStorage.error || (prefs.windowContext.cfg.updateStorage.count ? prefs.windowContext.countLabel(prefs.windowContext.cfg.updateStorage.count, "archivo", "archivos") + " · " + prefs.windowContext.cfg.updateStorage.size : "No hay instaladores en caché")) : "Sin datos"; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: prefs.windowContext; buttonFont: prefs.buttonFont; text: "Limpiar caché de actualizaciones"; enabled: !prefs.pageBackend.busy && !!(prefs.windowContext.cfg.updateStorage && prefs.windowContext.cfg.updateStorage.count); onClicked: prefs.windowContext.requestUpdateCleanup() }
            Shared.Small { themeWindow: prefs.windowContext; text: "Los instaladores volverán a descargarse cuando sea necesario. No se eliminan clases ni ajustes."; Layout.fillWidth: true }
        }
    }
    Widgets.Card { themeWindow: prefs.windowContext; id: notificationCard
        Layout.fillWidth: true
        Shared.Section { themeWindow: prefs.windowContext; symbol: "settings"; label: "Notificaciones" }
        Widgets.DesktopSwitch { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend; preference: "notifications"; text: "Activar notificaciones del sistema"; checked: !!prefs.windowContext.desktopPrefs.notifications; enabled: !prefs.pageBackend.busy }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; text: !prefs.windowContext.desktopPrefs.notificationChecked ? "La disponibilidad depende del servicio de notificaciones del escritorio." : prefs.windowContext.desktopPrefs.notificationAvailable ? "Servicio de notificaciones disponible." : "No se ha podido contactar con el servicio de notificaciones. Los avisos internos y el registro siguen disponibles." }
        Repeater {
            model: [{key:"recording",label:"Inicio y fin de grabación"},{key:"transcription",label:"Transcripciones completadas"},{key:"summary",label:"Resúmenes disponibles"},{key:"upcoming",label:"Próximas clases (5 minutos antes)"},{key:"error",label:"Errores importantes"},{key:"warning",label:"Advertencias técnicas"}]
            Widgets.DesktopSwitch { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend; required property var modelData
                preference: modelData.key; text: modelData.label
                checked: !!prefs.windowContext.desktopPrefs.categories[modelData.key]
                enabled: !prefs.pageBackend.busy && !!prefs.windowContext.desktopPrefs.notifications
            }
        }
        Widgets.Separator { themeWindow: prefs.windowContext }
        Widgets.DesktopSwitch { themeWindow: prefs.windowContext; pageBackend: prefs.pageBackend; preference: "backgroundOnly"; text: "Notificar solo en segundo plano"; checked: !!prefs.windowContext.desktopPrefs.backgroundOnly; enabled: !prefs.pageBackend.busy && !!prefs.windowContext.desktopPrefs.notifications }
        Shared.Small { themeWindow: prefs.windowContext; Layout.fillWidth: true; text: "Los avisos no incluyen nombres de asignaturas ni contenido de clases. El sistema puede silenciar las notificaciones según sus preferencias." }
    }
}
