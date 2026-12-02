import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../widgets" as Widgets
import ".." as Desktop

ColumnLayout {
    id: recordingRoot
    required property var windowContext
    required property var pageBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: recordingRoot.windowContext.cardSpacing
    Widgets.PageTitle { themeWindow: recordingRoot.windowContext; headingFont: recordingRoot.headingFont; label: "Grabaciones"; description: "Graba y transcribe tus clases en tu ordenador. Puedes navegar por Estudio mientras escucha." }
    Widgets.Card { themeWindow: recordingRoot.windowContext; Layout.fillWidth: true
        RowLayout {
            Layout.fillWidth: true
            Shared.Section { themeWindow: recordingRoot.windowContext; symbol: "mic"; label: "Grabadora"; Layout.fillWidth: true }
            Widgets.Pill { themeWindow: recordingRoot.windowContext; label: recordingRoot.windowContext.recordingLabel; tint: recordingRoot.windowContext.activelyRecording ? "#E5484D" : recordingRoot.windowContext.waitingSchedule ? "#E0560F" : recordingRoot.windowContext.statusTint(label) }
        }
        Shared.Head { themeWindow: recordingRoot.windowContext; headingFont: recordingRoot.headingFont; text: recordingRoot.windowContext.rec.subject || (recordingRoot.windowContext.waitingSchedule ? "Escucha automática activada" : "Sin clase activa"); Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter }
        Label { text: recordingRoot.windowContext.clock(recordingRoot.windowContext.rec.seconds); font.family: recordingRoot.clockFont; font.pixelSize: 43; font.weight: Font.DemiBold; color: recordingRoot.windowContext.activelyRecording ? recordingRoot.windowContext.recordColor : recordingRoot.windowContext.ink; Layout.alignment: Qt.AlignHCenter }
        Widgets.Wave { themeWindow: recordingRoot.windowContext; pageBackend: recordingRoot.pageBackend; level: recordingRoot.pageBackend.audioLevel; listening: recordingRoot.windowContext.rec.active }
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            Shared.Small { themeWindow: recordingRoot.windowContext; text: "Nivel de entrada" }
            Shared.Small { themeWindow: recordingRoot.windowContext; visible: recordingRoot.windowContext.rec.active && (recordingRoot.windowContext.rec.meterIntervalMs||0)>100; text: "Medidor estándar"; color: recordingRoot.windowContext.warningColor }
            ProgressBar { id: meter; from: 0; to: 1; value: recordingRoot.pageBackend.audioLevel; Layout.fillWidth: true; implicitHeight: 8; padding: 0; Accessible.name: "Nivel de entrada"
                background: Rectangle { color: recordingRoot.windowContext.line; radius: 4 }
                contentItem: Item { clip: true; Rectangle { width: meter.visualPosition*parent.width; height: parent.height; radius: 4; color: recordingRoot.windowContext.teal; Behavior on width { NumberAnimation { duration: 48; easing.type: Easing.Linear } } } }
            }
        }
        Shared.Body { themeWindow: recordingRoot.windowContext; visible: !recordingRoot.windowContext.rec.loading; text: !recordingRoot.windowContext.rec.modelReady && !recordingRoot.windowContext.rec.active ? "No hay un modelo de voz listo. Consulta el registro o reintenta la carga." : recordingRoot.windowContext.rec.status; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; color: recordingRoot.windowContext.mute }
        ColumnLayout {
            visible: !!recordingRoot.windowContext.rec.loading; Layout.fillWidth: true; spacing: 9
            RowLayout {
                id: preparationRow
                objectName: "modelPreparationRow"
                Layout.fillWidth: true; spacing: 10
                Item { Layout.fillWidth: true; Layout.preferredWidth: 1 }
                Item {
                    id: preparationSpinner
                    objectName: "modelPreparationSpinner"
                    visible: recordingRoot.windowContext.modelPreparation.phase === "downloading"
                    Layout.preferredWidth: 30; Layout.preferredHeight: 30
                    Layout.alignment: Qt.AlignVCenter
                    Accessible.ignored: true
                    property int phase: 0
                    readonly property bool motion: recordingRoot.windowContext.dash.appearance.skyMotion !== false
                    Repeater {
                        model: 12
                        delegate: Rectangle {
                            required property int index
                            objectName: "modelPreparationDot-" + index
                            readonly property real angle: index * Math.PI / 6 - Math.PI / 2
                            readonly property int age: (preparationSpinner.phase - index + 12) % 12
                            width: 4.5; height: width; radius: width / 2
                            x: (preparationSpinner.width - width) / 2 + 11.5 * Math.cos(angle)
                            y: (preparationSpinner.height - height) / 2 + 11.5 * Math.sin(angle)
                            color: recordingRoot.windowContext.accent
                            opacity: 0.22 + 0.78 * Math.pow(1 - age / 11, 2)
                            antialiasing: true
                            Behavior on opacity {
                                enabled: preparationSpinner.motion
                                NumberAnimation { duration: 85; easing.type: Easing.Linear }
                            }
                        }
                    }
                    Timer {
                        interval: 85; repeat: true
                        running: preparationSpinner.visible && recordingRoot.windowContext.visible && recordingRoot.windowContext.visibility !== Window.Minimized && preparationSpinner.motion
                        onTriggered: preparationSpinner.phase = (preparationSpinner.phase + 1) % 12
                    }
                }
                Shared.Body { themeWindow: recordingRoot.windowContext; objectName: "modelPreparationTitle"
                    text: recordingRoot.windowContext.preparationLabel + "…"
                    font.pixelSize: 18; font.weight: Font.DemiBold
                    Layout.alignment: Qt.AlignVCenter
                    Layout.maximumWidth: Math.max(0, preparationRow.width - 70)
                }
                Item { Layout.fillWidth: true; Layout.preferredWidth: 1 }
            }
            Shared.Body { themeWindow: recordingRoot.windowContext; text: "Podrás grabar cuando termine."; color: recordingRoot.windowContext.mute; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter }
            Shared.Body { themeWindow: recordingRoot.windowContext; text: recordingRoot.windowContext.modelPreparation.text || "Preparando Whisper…"; Layout.fillWidth: true; color: recordingRoot.windowContext.mute }
            ProgressBar {
                id: modelProgress
                objectName: "modelPreparationProgress"
                Layout.fillWidth: true; from: 0; to: 100
                implicitHeight: 10; padding: 0
                indeterminate: recordingRoot.windowContext.modelPreparation.phase !== "downloading" || typeof recordingRoot.windowContext.modelPreparation.percent !== "number"
                value: indeterminate ? 0 : recordingRoot.windowContext.modelPreparation.percent
                Accessible.name: indeterminate ? "Preparación del modelo en curso" : "Progreso del archivo del modelo"
                background: Rectangle { color: recordingRoot.windowContext.line }
                contentItem: Item {
                    id: progressTrack
                    clip: true
                    Rectangle {
                        objectName: "modelPreparationFill"
                        visible: !modelProgress.indeterminate
                        width: parent.width * modelProgress.visualPosition; height: parent.height
                        color: recordingRoot.windowContext.accent
                    }
                    Item {
                        id: progressGaps
                        objectName: "modelPreparationGaps"
                        anchors.fill: parent
                        visible: modelProgress.indeterminate
                        readonly property bool motion: recordingRoot.windowContext.dash.appearance.skyMotion !== false
                        property real travel: 0.5
                        Rectangle { anchors.fill: parent; color: recordingRoot.windowContext.accent }
                        Repeater {
                            model: 3
                            delegate: Rectangle {
                                required property int index
                                objectName: "modelPreparationGap-" + index
                                width: Math.min(16, Math.max(4, progressGaps.width * 0.045))
                                height: progressGaps.height
                                color: recordingRoot.windowContext.line
                                // Stagger the gaps and slow them near the middle of the bar.
                                readonly property real t: Math.max(0, Math.min(1, (progressGaps.travel - index * 0.12) / 0.76))
                                readonly property real gapPosition: t + 0.12 * Math.sin(2 * Math.PI * t)
                                x: progressGaps.motion ? (progressGaps.width + width) * gapPosition - width
                                                       : (progressGaps.width - width) / 2 + (index - 1) * (width + 10)
                            }
                        }
                        NumberAnimation on travel {
                            from: 0; to: 1; duration: 1800; loops: Animation.Infinite
                            running: progressGaps.visible && recordingRoot.windowContext.visible && recordingRoot.windowContext.visibility !== Window.Minimized && progressGaps.motion
                            onStopped: progressGaps.travel = 0.5
                        }
                    }
                }
            }
            Shared.Body { themeWindow: recordingRoot.windowContext; visible: !modelProgress.indeterminate; text: visible ? recordingRoot.windowContext.modelPreparation.percent + " % del archivo" : ""; Layout.fillWidth: true; color: recordingRoot.windowContext.mute }
        }
        Widgets.JButton { themeWindow: recordingRoot.windowContext; buttonFont: recordingRoot.buttonFont; text: "Reintentar carga del modelo"; visible: !recordingRoot.windowContext.rec.loading && !recordingRoot.windowContext.rec.modelReady && !recordingRoot.windowContext.rec.active && !recordingRoot.windowContext.rec.draining; enabled: !recordingRoot.pageBackend.busy; Layout.alignment: Qt.AlignHCenter; onClicked: recordingRoot.pageBackend.retryModel() }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            Widgets.JButton { themeWindow: recordingRoot.windowContext; buttonFont: recordingRoot.buttonFont; primary: !recordingRoot.windowContext.rec.active; danger: recordingRoot.windowContext.rec.active; text: recordingRoot.windowContext.rec.active ? (recordingRoot.windowContext.waitingSchedule ? "Desactivar automático" : "Detener escucha") : "Grabar ahora"; enabled: !recordingRoot.pageBackend.busy && (recordingRoot.windowContext.rec.active || recordingRoot.windowContext.canStart); onClicked: { if(recordingRoot.windowContext.rec.active) recordingRoot.windowContext.requestRecordingStop(); else recordingRoot.windowContext.beginRecording() } }
            Widgets.JButton { themeWindow: recordingRoot.windowContext; buttonFont: recordingRoot.buttonFont; text: "Cambiar asignatura"; enabled: !recordingRoot.pageBackend.busy && recordingRoot.windowContext.rec.active && recordingRoot.windowContext.dash.subjects.length>0; onClicked: { recordingRoot.windowContext.requestSubjectChange() } }
        }
        Widgets.Separator { themeWindow: recordingRoot.windowContext }
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            ColumnLayout { Layout.fillWidth: true; spacing: 3
                Shared.Body { themeWindow: recordingRoot.windowContext; text: "Escucha automática según horario"; font.weight: Font.DemiBold }
                Shared.Small { themeWindow: recordingRoot.windowContext; text: recordingRoot.windowContext.dash.schedule.length ? "Estudio escucha en segundo plano y guarda solo las clases programadas." : "Añade franjas al horario para activar este modo."; Layout.fillWidth: true }
            }
            Widgets.JButton { themeWindow: recordingRoot.windowContext; buttonFont: recordingRoot.buttonFont; text: recordingRoot.windowContext.rec.active && recordingRoot.windowContext.rec.mode==="auto" ? "Desactivar" : recordingRoot.windowContext.dash.schedule.length ? "Activar automático" : "Configurar horario"; enabled: !recordingRoot.pageBackend.busy && (recordingRoot.windowContext.rec.active && recordingRoot.windowContext.rec.mode==="auto" || !recordingRoot.windowContext.rec.active && (!recordingRoot.windowContext.dash.schedule.length || recordingRoot.windowContext.canStart)); onClicked: { if(recordingRoot.windowContext.rec.active) recordingRoot.windowContext.requestRecordingStop(); else if(!recordingRoot.windowContext.dash.schedule.length) recordingRoot.windowContext.navigate("Horario"); else recordingRoot.windowContext.requestAutomaticRecording() } }
        }
        Widgets.Separator { themeWindow: recordingRoot.windowContext }
        Widgets.AutoSummaryControl { themeWindow: recordingRoot.windowContext; pageBackend: recordingRoot.pageBackend }
        Shared.Small { themeWindow: recordingRoot.windowContext; text: "El comportamiento al cerrar se configura en Ajustes. Para detener la escucha y salir, usa Ctrl+Q o el menú de la bandeja."; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter }
    }
    Widgets.Card { themeWindow: recordingRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: recordingRoot.windowContext; symbol: "settings"; label: "Entrada de audio" }
        RowLayout {
            Shared.JCombo { themeWindow: recordingRoot.windowContext; id: micPicker; Layout.fillWidth: true; model: (recordingRoot.windowContext.cfg.microphones || [""]).map(function(x){return x || "Predeterminado del sistema"}); currentIndex: Math.max(0,recordingRoot.windowContext.idx(recordingRoot.windowContext.cfg.microphones||[""],recordingRoot.windowContext.cfg.microphone||"")); enabled: recordingRoot.windowContext.canEdit && !!recordingRoot.windowContext.cfg.microphones; onActivated: recordingRoot.pageBackend.selectMicrophone((recordingRoot.windowContext.cfg.microphones||[""])[currentIndex]) }
            Widgets.JButton { themeWindow: recordingRoot.windowContext; buttonFont: recordingRoot.buttonFont; text: "Buscar entradas"; enabled: recordingRoot.windowContext.canEdit; onClicked: recordingRoot.pageBackend.refreshMicrophones() }
            Widgets.JButton { themeWindow: recordingRoot.windowContext; buttonFont: recordingRoot.buttonFont; text: "Probar micrófono"; enabled: recordingRoot.windowContext.canEdit; onClicked: recordingRoot.pageBackend.testMicrophone() }
        }
    }
    Widgets.Card { themeWindow: recordingRoot.windowContext; Layout.fillWidth: true
        RowLayout {
            Layout.fillWidth: true
            Shared.Section { themeWindow: recordingRoot.windowContext; symbol: "doc"; label: "Transcripción en directo"; Layout.fillWidth: true }
            Widgets.Pill { themeWindow: recordingRoot.windowContext; visible: recordingRoot.windowContext.transcriptRunning; label: recordingRoot.windowContext.rec.recording ? "En curso" : "Transcribiendo"; tint: recordingRoot.windowContext.statusTint(label) }
        }
        Shared.Small { themeWindow: recordingRoot.windowContext; visible: recordingRoot.windowContext.transcriptRunning; text: recordingRoot.windowContext.rec.recording ? "Capturando audio. El texto se añade al procesar cada fragmento." : "Procesando los últimos fragmentos de audio…"; Layout.fillWidth: true }
        Shared.Small { themeWindow: recordingRoot.windowContext; visible: !!recordingRoot.windowContext.rec.liveClassId; text: (recordingRoot.windowContext.rec.recording ? "Clase actual · " : "Última clase · ") + (recordingRoot.windowContext.rec.liveSubject || "Sin asignatura"); Layout.fillWidth: true }
        Shared.SkeletonBlock { themeWindow: recordingRoot.windowContext; objectName: "liveTranscriptSkeleton"; visible: (recordingRoot.windowContext.activelyRecording || (!!recordingRoot.windowContext.rec.active && recordingRoot.windowContext.rec.mode !== "auto") || recordingRoot.windowContext.transcriptRunning) && liveModel.count === 0; lines: 4 }
        Widgets.Empty { themeWindow: recordingRoot.windowContext; visible: !recordingRoot.windowContext.activelyRecording && !(recordingRoot.windowContext.rec.active && recordingRoot.windowContext.rec.mode !== "auto") && !recordingRoot.windowContext.transcriptRunning && liveModel.count === 0; label: "La transcripción aparecerá aquí cuando Whisper procese los primeros fragmentos." }
        ListView {
            id: liveList
            objectName: "liveTranscriptList"
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(440, Math.max(170, recordingRoot.windowContext.height * .45))
            visible: liveModel.count > 0
            clip: true
            layer.enabled: liveFade.active
            layer.sourceRect: Qt.rect(0, 0, width, height)
            layer.smooth: true
            layer.effect: liveFade.effect
            spacing: 6
            boundsBehavior: Flickable.StopAtBounds
            reuseItems: true
            activeFocusOnTab: true
            model: ListModel { id: liveModel }
            property string displayedClass: ""
            property bool following: true
            property bool syncing: false
            function followEnd() {
                if (following && count) { forceLayout(); positionViewAtEnd() }
            }
            function syncTranscript() {
                var incoming = recordingRoot.windowContext.rec.liveSegments || []
                var cid = recordingRoot.windowContext.rec.liveClassId || ""
                syncing = true
                if (cid !== displayedClass || incoming.length < liveModel.count) {
                    liveModel.clear()
                    displayedClass = cid
                    following = true
                }
                var added = incoming.length > liveModel.count
                for (var i = liveModel.count; i < incoming.length; ++i)
                    liveModel.append({stamp: incoming[i].time, words: incoming[i].text})
                syncing = false
                if (added && following) Qt.callLater(followEnd)
            }
            function updateFollowing() {
                following = atYEnd || contentY + height >= originY + contentHeight - 12
            }
            Component.onCompleted: syncTranscript()
            Component.onDestruction: { if (recordingRoot.windowContext) recordingRoot.windowContext.liveScrollHovered = false }
            Connections {
                target: recordingRoot.windowContext
                function onRecChanged() { liveList.syncTranscript() }
            }
            onContentYChanged: {
                if (!syncing && (moving || liveBar.pressed)) updateFollowing()
            }
            onMovementEnded: updateFollowing()
            Keys.onPressed: function(event) {
                var delta = event.key === Qt.Key_Up ? -90 : event.key === Qt.Key_Down ? 90 : event.key === Qt.Key_PageUp ? -height : event.key === Qt.Key_PageDown ? height : 0
                if (event.key === Qt.Key_End) { following = true; followEnd(); event.accepted = true }
                else if (event.key === Qt.Key_Home) { positionViewAtBeginning(); updateFollowing(); event.accepted = true }
                else if (delta) {
                    contentY = Math.max(originY, Math.min(originY + Math.max(0, contentHeight-height), contentY+delta))
                    updateFollowing(); event.accepted = true
                }
            }
            readonly property bool interceptWheel: liveHover.hovered && contentHeight > height + 0.5
            onInterceptWheelChanged: { if (recordingRoot.windowContext) recordingRoot.windowContext.liveScrollHovered = interceptWheel }
            HoverHandler { id: liveHover }
            WheelHandler {
                target: null
                acceptedDevices: PointerDevice.Mouse
                acceptedModifiers: Qt.NoModifier
                orientation: Qt.Vertical
                enabled: liveList.contentHeight > liveList.height + 0.5
                onWheel: function(event) {
                    var delta = event.pixelDelta.y || event.angleDelta.y * 90 / 120
                    if (!delta) { event.accepted = false; return }
                    liveList.cancelFlick()
                    liveList.contentY = Math.max(liveList.originY, Math.min(liveList.originY + Math.max(0, liveList.contentHeight-liveList.height), liveList.contentY-delta))
                    liveList.updateFollowing()
                    event.accepted = true
                }
            }
            ScrollBar.vertical: ScrollBar {
                id: liveBar
                policy: ScrollBar.AsNeeded
                width: 18; padding: 4.5; topPadding: 3; bottomPadding: 3
                background: Item { Rectangle { anchors.horizontalCenter: parent.horizontalCenter; anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.topMargin: 3; anchors.bottomMargin: 3; width: 10; radius: 5; color: recordingRoot.windowContext.theme.scrollTrackInk; opacity: liveBar.hovered || liveBar.pressed ? recordingRoot.windowContext.theme.scrollTrackActiveOpacity : recordingRoot.windowContext.theme.scrollTrackOpacity } }
                contentItem: Rectangle { implicitWidth: 9; implicitHeight: 24; radius: width/2; color: recordingRoot.windowContext.scrollAccent }
                Accessible.name: "Desplazamiento de la transcripción"
            }
            delegate: Rectangle {
                required property string stamp
                required property string words
                width: Math.max(0, liveList.width-16)
                height: fragmentContent.implicitHeight+18
                color: recordingRoot.windowContext.paper; radius: 10
                ColumnLayout {
                    id: fragmentContent
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 9
                    spacing: 4
                    Shared.Small { themeWindow: recordingRoot.windowContext; text: stamp; font.family: recordingRoot.clockFont; Layout.fillWidth: true }
                    Shared.Body { themeWindow: recordingRoot.windowContext; text: words; Layout.fillWidth: true }
                }
            }
        }
        Desktop.ScrollEdgeFade {
            id: liveFade
            objectName: "liveTranscriptFade"
            viewport: liveList
            scrollbarGutter: liveBar.width
            fadeDepth: 18
        }
        RowLayout {
            Layout.fillWidth: true
            visible: liveModel.count > 0
            Shared.Small { themeWindow: recordingRoot.windowContext; text: liveModel.count === 1 ? "1 fragmento transcrito" : liveModel.count + " fragmentos transcritos"; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: recordingRoot.windowContext; buttonFont: recordingRoot.buttonFont; objectName: "followLiveTranscript"; visible: !liveList.following; text: "Volver al final"; onClicked: { liveList.following = true; liveList.followEnd() } }
        }
    }
}
