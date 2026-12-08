import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Shared controls and a sandboxed preview; only preferenceChanged persists data.
ColumnLayout {
    id: options
    property var prefs: ({})
    property var colors: ({})
    property var skyState: ({})
    property bool active: true
    property bool fullBackgroundPreview: false
    property bool advancedOpen: false
    readonly property var previewWeather: demoPicker.currentValue === "auto" ? null : options.samples[demoPicker.currentValue] || null
    signal preferenceChanged(string key, var value)
    spacing: 10
    readonly property int savedOpacity: prefs.cardOpacity || 87
    readonly property int savedSpacing: prefs.cardSpacing || 20
    property int draftOpacity: savedOpacity
    property int draftSpacing: savedSpacing
    readonly property real previewOpacity: Math.max(draftOpacity, colors.minCardOpacity || 60) / 100
    readonly property int previewSpacing: draftSpacing
    onSavedOpacityChanged: if (!opacitySlider || !opacitySlider.pressed) draftOpacity = savedOpacity
    onSavedSpacingChanged: if (!spacingSlider || !spacingSlider.pressed) draftSpacing = savedSpacing
    onEnabledChanged: if (enabled) { draftOpacity = savedOpacity; draftSpacing = savedSpacing }
    readonly property var samples: skyState.weatherSamples || ({})
    readonly property var previewModes: [{label:"Condición actual",value:"auto"},{label:"Despejado",value:"clear"},{label:"Parcialmente nuboso",value:"partly_cloudy"},{label:"Cubierto",value:"overcast"},{label:"Lluvia",value:"rain"},{label:"Tormenta",value:"storm"},{label:"Nieve",value:"snow"},{label:"Niebla",value:"fog"}]
    function rgba(color, alpha) { var c=Qt.color(color); return Qt.rgba(c.r,c.g,c.b,alpha) }
    function saveNumber(key, value) { if (Math.round(value)!==prefs[key]) preferenceChanged(key,Math.round(value)) }
    component Field : Label {
        Layout.fillWidth: true; color: options.colors.ink || "#0d2340"; wrapMode: Text.Wrap; font.weight: Font.DemiBold
    }
    component Hint : Label {
        Layout.fillWidth: true; color: options.colors.muted || "#54657b"; wrapMode: Text.Wrap; font.pixelSize: 12
    }
    component Range : Slider {
        id: range
        Layout.fillWidth: true; implicitHeight: 34; stepSize: 1; snapMode: Slider.SnapAlways
        background: Rectangle {
            x: range.leftPadding; y: range.topPadding+range.availableHeight/2-height/2; width: range.availableWidth; height: 6; radius: 3
            color: options.colors.line || "#dce4ef"
            Rectangle { width: range.visualPosition*parent.width; height: parent.height; radius: 3; color: options.colors.accent || "#2563eb" }
        }
        handle: Rectangle {
            x: range.leftPadding+range.visualPosition*(range.availableWidth-width); y: range.topPadding+range.availableHeight/2-height/2
            width: 20; height: 20; radius: 10; color: options.colors.accent || "#2563eb"
            border.color: range.activeFocus ? options.colors.ink : options.colors.surface; border.width: 2
        }
    }
    component Toggle : Switch {
        id: toggle
        Layout.fillWidth: true; spacing: 10; padding: 2
        implicitHeight: Math.max(34, contentItem.implicitHeight+4)
        opacity: enabled ? 1 : .55
        indicator: Rectangle {
            width: 42; height: 24; radius: 12
            x: toggle.leftPadding; y: (toggle.height-height)/2
            color: toggle.checked ? options.colors.accent : options.colors.switchOff
            border.width: toggle.visualFocus ? 2 : 0; border.color: options.colors.accentInk
            Rectangle {
                width: 18; height: 18; radius: 9; y: 3
                x: 3 + 18*toggle.visualPosition
                color: toggle.checked ? options.colors.onAccent : "white"
                Behavior on x { NumberAnimation { duration: 120 } }
            }
        }
        contentItem: Label { text: toggle.text; color: toggle.enabled ? options.colors.ink : options.colors.muted; font: toggle.font; leftPadding: toggle.indicator.width+toggle.spacing; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; textFormat: Text.PlainText }
        background: Rectangle { radius: 9; color: toggle.enabled && toggle.hovered ? options.colors.controlHover : "transparent" }
    }
    component Picker : ComboBox {
        id: picker
        Layout.fillWidth: true; implicitHeight: 40; textRole: "label"; valueRole: "value"; leftPadding: 12; rightPadding: 34
        contentItem: Label { text: picker.displayText; color: options.colors.ink; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
        indicator: Chevron { x: picker.width-width-13; y: (picker.height-height)/2; strokeColor: options.colors.muted }
        background: Rectangle {
            radius: 11
            color: !picker.enabled ? options.colors.disabled : picker.down || picker.popup.visible ? options.colors.controlPressed : picker.hovered ? options.colors.controlHover : options.colors.control
            border.color: options.colors.controlAccentInk; border.width: picker.visualFocus ? 2 : 0
        }
        delegate: ItemDelegate {
            id: option
            required property int index
            width: ListView.view ? ListView.view.width : picker.width-8
            text: picker.textAt(index); implicitHeight: 36; highlighted: picker.highlightedIndex===index
            contentItem: Label { text: option.text; color: options.colors.ink; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
            background: Rectangle {
                radius: 0
                topLeftRadius: option.index === 0 ? 9 : 0
                topRightRadius: topLeftRadius
                bottomLeftRadius: option.index === picker.count - 1 ? 9 : 0
                bottomRightRadius: bottomLeftRadius
                color: option.highlighted || option.hovered ? options.colors.menuHover : option.index === picker.currentIndex ? options.colors.menuSelected : "transparent"
            }
        }
        popup: Popup {
            y: picker.height+3; width: picker.width; padding: 4; implicitHeight: Math.min(290, menu.contentHeight+8)
            contentItem: ListView { id: menu; clip: true; model: picker.popup.visible ? picker.delegateModel : null; currentIndex: picker.highlightedIndex; ScrollIndicator.vertical: ScrollIndicator {} }
            background: Rectangle { color: options.colors.menu; border.width: 0; radius: 13 }
        }
    }
    ButtonGroup { id: weatherGroup; exclusive: true }
    component WeatherChoice : RadioButton {
        id: choice
        Layout.fillWidth: true
        ButtonGroup.group: weatherGroup
        indicator: Rectangle {
            implicitWidth: 20; implicitHeight: 20; x: choice.leftPadding; y: (choice.height-height)/2
            radius: 10; color: options.colors.surface; border.width: choice.activeFocus ? 2 : 1
            border.color: choice.enabled && (choice.checked || choice.activeFocus) ? options.colors.accent : options.colors.border
            Rectangle { anchors.centerIn: parent; width: 10; height: 10; radius: 5; visible: choice.checked; color: options.colors.accent }
        }
        contentItem: Label {
            text: choice.text; color: choice.enabled ? options.colors.ink : options.colors.muted
            leftPadding: 29; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap
        }
    }
    Rectangle {
        id: advancedSection
        objectName: "skyAdvancedSection"
        Layout.fillWidth: true
        implicitHeight: advancedLayout.implicitHeight + 20
        radius: 12
        color: options.colors.disclosure
        border.width: 0
        ColumnLayout {
            id: advancedLayout
            anchors.fill: parent
            anchors.margins: 10
            spacing: 12
            Button {
                id: advancedButton
                objectName: "skyAdvancedToggle"
                Layout.fillWidth: true
                implicitHeight: Math.max(48, contentItem.implicitHeight + 16)
                padding: 8
                text: "Opciones avanzadas"
                onClicked: options.advancedOpen = !options.advancedOpen
                Accessible.description: options.advancedOpen ? "Ocultar opciones avanzadas" : "Mostrar opciones avanzadas"
                contentItem: RowLayout {
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Label { Layout.fillWidth: true; text: advancedButton.text; color: options.colors.ink; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
                        Label { Layout.fillWidth: true; text: "Tarjetas, meteorología y animaciones"; color: options.colors.muted; font.pixelSize: 12; wrapMode: Text.Wrap }
                    }
                    Chevron { objectName: "skyAdvancedChevron"; Layout.alignment: Qt.AlignVCenter; strokeColor: options.colors.muted; expanded: options.advancedOpen }
                }
                background: Rectangle { radius: 8; color: advancedButton.down ? options.colors.controlPressed : advancedButton.hovered ? options.colors.controlHover : "transparent"; border.width: advancedButton.visualFocus ? 2 : 0; border.color: options.colors.controlAccentInk }
            }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: options.colors.border; visible: options.advancedOpen }
            ColumnLayout {
                objectName: "skyAdvancedOptions"
                Layout.fillWidth: true; spacing: 10
                visible: options.advancedOpen
                RowLayout {
                    Layout.fillWidth: true
                    Field { text: "Opacidad de las tarjetas" }
                    Label { text: options.draftOpacity+" %"; color: options.colors.ink }
                }
                Range {
                    id: opacitySlider; objectName: "cardOpacitySlider"; from: 60; to: 100; value: options.draftOpacity
                    Accessible.name: "Opacidad de las tarjetas"
                    onMoved: { options.draftOpacity = Math.round(value); if (!pressed) options.saveNumber("cardOpacity", options.draftOpacity) }
                    onPressedChanged: if (!pressed) options.saveNumber("cardOpacity", options.draftOpacity)
                }
                Hint { visible: options.colors.minCardOpacity > options.draftOpacity; text: "Para conservar el contraste del texto, se aplica un mínimo de "+options.colors.minCardOpacity+" % en este tema." }
                RowLayout {
                    Layout.fillWidth: true
                    Field { text: "Separación entre tarjetas" }
                    Label { text: options.draftSpacing+" px"; color: options.colors.ink }
                }
                Range {
                    id: spacingSlider; objectName: "cardSpacingSlider"; from: 12; to: 32; value: options.draftSpacing
                    Accessible.name: "Separación entre tarjetas"
                    onMoved: { options.draftSpacing = Math.round(value); if (!pressed) options.saveNumber("cardSpacing", options.draftSpacing) }
                    onPressedChanged: if (!pressed) options.saveNumber("cardSpacing", options.draftSpacing)
                }
                Field { text: "Meteorología del cielo" }
                WeatherChoice {
                    objectName: "weatherProceduralOption"; text: "Simulada · evoluciona durante el día"
                    checked: options.prefs.weatherMode !== "clear"
                    onClicked: options.preferenceChanged("weatherMode", "procedural")
                }
                WeatherChoice {
                    objectName: "weatherClearOption"; text: "Siempre despejado"
                    checked: options.prefs.weatherMode === "clear"
                    onClicked: options.preferenceChanged("weatherMode", "clear")
                }
                WeatherChoice {
                    objectName: "weatherRealOption"; text: "Meteorología real · En desarrollo"
                    enabled: false; checked: false
                    Accessible.description: "Disponible en una futura versión. No consulta datos meteorológicos."
                }
                Hint { text: "El tiempo es decorativo y se simula sin Internet. No representa las condiciones reales de tu ubicación." }
                Toggle { objectName: "skyMotionToggle"; text: "Animaciones atmosféricas"; checked: options.prefs.skyMotion !== false; onToggled: options.preferenceChanged("skyMotion",checked) }
                Toggle { objectName: "skyLightningToggle"; text: "Efectos luminosos de tormenta (opcionales)"; checked: options.prefs.lightning !== false; enabled: options.prefs.skyMotion !== false; onToggled: options.preferenceChanged("lightning",checked) }
                Hint { text: "Sin destellos de pantalla completa. Desactiva las animaciones para reducir movimiento y consumo de recursos." }
                Button {
                    id: resetButton; text: "Restablecer ajustes del cielo y las tarjetas"
                    onClicked: options.preferenceChanged("reset",true)
                    Layout.fillWidth: true
                    contentItem: Label { text: resetButton.text; color: options.colors.ink; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap }
                    background: Rectangle { radius: 10; color: resetButton.down ? options.colors.controlPressed : resetButton.hovered ? options.colors.controlHover : options.colors.control; border.color: options.colors.controlAccentInk; border.width: resetButton.visualFocus ? 2 : 0 }
                }
            }
        }
    }
    Field { text: "Vista previa · condiciones de ejemplo" }
    Picker { id: demoPicker; objectName: "weatherPreviewPicker"; model: options.previewModes; currentIndex: 0; Accessible.name: "Condición de ejemplo" }
    Item {
        id: preview
        objectName: "weatherAppearancePreview"
        Layout.fillWidth: true; implicitHeight: 192; clip: true
        SkyScene {
            id: demoSky; objectName: "weatherDemoSky"; anchors.fill: parent
            skyState: options.skyState; weatherOverride: options.previewWeather
            compact: true
            motion: options.prefs.skyMotion !== false; lightning: options.prefs.lightning !== false
            running: options.active && preview.visible
        }
        RowLayout {
            objectName: "appearancePreviewCards"
            anchors.fill: parent; anchors.margins: 16; spacing: options.previewSpacing
            Repeater {
                model: ["Tu jornada", "Mis clases"]
                Rectangle {
                    required property string modelData
                    Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignBottom; implicitHeight: 84; radius: 12
                    objectName: "appearancePreviewCard-" + modelData
                    color: options.rgba(options.colors.surface,options.previewOpacity)
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 10; spacing: 6
                        Label { Layout.fillWidth: true; text: parent.parent.modelData; color: options.colors.ink; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        Rectangle { Layout.fillWidth: true; height: 7; radius: 3; color: options.rgba(options.colors.accent,.35) }
                        Rectangle { Layout.preferredWidth: parent.width*.65; height: 7; radius: 3; color: options.rgba(options.colors.accent,.22) }
                    }
                }
            }
        }
    }
    Hint { text: "Opacidad efectiva: "+Math.round(options.previewOpacity*100)+" % · Separación: "+options.previewSpacing+" px" }
    Hint { text: options.fullBackgroundPreview ? "La condición de ejemplo también se muestra en el cielo del asistente. Al salir de Apariencia se restaura la condición actual. No se guarda ni modifica la hora." : "La condición de ejemplo no modifica el tiempo del día ni se guarda." }

}
