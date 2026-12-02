import QtQuick

// Shared, offline scene. Weather is data, never a network request.
Item {
    id: scene
    property var skyState: ({})
    property var weatherOverride: null
    property bool motion: true
    property bool lightning: false
    property bool running: visible
    readonly property var atmospheric: weatherOverride || skyState.weather || ({})
    readonly property var bodies: skyState.celestial || ({})
    readonly property var clouds: atmospheric.clouds || []
    property real cover: atmospheric.cloudCover || 0
    Behavior on cover { enabled: scene.moving; NumberAnimation { duration: 1800 } }
    readonly property real visibilityFactor: atmospheric.visibility === undefined ? 1 : atmospheric.visibility
    readonly property real wind: atmospheric.wind || 0
    readonly property real nightAmount: Math.max(0, Math.min(1, (4 - (skyState.altitude || 0))/18))
    readonly property bool moving: motion && running && visible
    property real elapsed: 0
    clip: true
    Accessible.ignored: true
    function mix(a,b,t) { a=Qt.color(a); b=Qt.color(b); return Qt.rgba(a.r+(b.r-a.r)*t,a.g+(b.g-a.g)*t,a.b+(b.b-a.b)*t,1) }
    function wrap(x,n) { return ((x%n)+n)%n }
    Timer { interval: 50; repeat: true; running: scene.moving && (scene.clouds.length > 0 || (scene.atmospheric.precipitation || "none") !== "none"); onTriggered: scene.elapsed += .05 }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: scene.skyState.top || "#8ec5ff"; Behavior on color { enabled: scene.moving; ColorAnimation { duration: 900 } } }
            GradientStop { position: .55; color: scene.skyState.middle || "#cfe6ff"; Behavior on color { enabled: scene.moving; ColorAnimation { duration: 900 } } }
            GradientStop { position: 1; color: scene.skyState.bottom || "#f3f8ff"; Behavior on color { enabled: scene.moving; ColorAnimation { duration: 900 } } }
        }
    }
    Item {
        id: scenery
        anchors.fill: parent
        clip: true
        Repeater {
            model: 45
            Rectangle {
                required property int index
                x: scenery.width*((index*73+11)%101)/101
                y: scenery.height*(.09+.65*((index*37+7)%97)/97)
                width: index%4===0 ? 2 : 1; height: width; radius: width/2; color: "white"
                opacity: (scene.skyState.stars || 0)*(1-scene.cover*.87)*scene.visibilityFactor*(index%3===0?.85:.45)
                Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 700 } }
            }
        }
        // Celestial positions are projected from the local astronomical state.
        Repeater {
            model: 2
            Item {
                id: orb
                required property int index
                readonly property bool lunar: index===1
                readonly property var position: (lunar ? scene.bodies.moon : scene.bodies.sun) || ({})
                // Adapt to both full windows and the smaller settings previews.
                readonly property real altitude: position.altitude === undefined ? -90 : position.altitude
                readonly property real illumination: lunar ? Math.max(0,Math.min(1,position.illumination === undefined ? 1 : position.illumination)) : 1
                readonly property real warmth: Math.max(0,Math.min(1,(24-altitude)/24))
                readonly property color glowTint: lunar ? "#b7d1ff" : scene.mix("#fff1c5", "#ffab62", warmth)
                width: Math.min(lunar ? 144 : 156,
                                Math.max(28,Math.min(scenery.width*.15,scenery.height*.19)),
                                scenery.width*.30,scenery.height*.30)
                height: width
                objectName: lunar ? "moonOrb" : "sunOrb"
                // Bind to the current ephemeris directly. Animating screen
                // coordinates also animates initial layout, resize and setup
                // time jumps, making the orb fly in from outside the window.
                // Real-time samples move only by the elapsed astronomical time.
                x: (position.x === undefined ? .5 : position.x)*scenery.width-width/2
                y: (position.y === undefined ? .5 : position.y)*scenery.height-height/2
                // The actual cloud sprites still pass in front of both bodies.
                // Attenuate less in broken cloud; retain dense cloud and fog.
                opacity: Math.max(0,Math.min(1,(altitude+3)/6)) * (1-scene.cover*.70)*scene.visibilityFactor
                visible: opacity > 0 && width > 0
                Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 800 } }
                Canvas {
                    id: halo
                    objectName: orb.lunar ? "moonHalo" : "sunHalo"
                    anchors.centerIn: parent
                    width: orb.width*3.1; height: width
                    readonly property color tint: orb.glowTint
                    // Moonlight fades with the illuminated fraction; the halo
                    // must not turn a new moon into a bright full moon.
                    opacity: orb.lunar ? .85*Math.sqrt(orb.illumination) : 1
                    onTintChanged: requestPaint()
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                    onAvailableChanged: if (available) requestPaint()
                    onPaint: {
                        var c=getContext("2d"), r=width/2
                        c.clearRect(0,0,width,height)
                        if (r <= 0) return
                        var g=c.createRadialGradient(r,r,0,r,r,r)
                        g.addColorStop(0,Qt.rgba(tint.r,tint.g,tint.b,.40))
                        g.addColorStop(.32,Qt.rgba(tint.r,tint.g,tint.b,.30))
                        g.addColorStop(.52,Qt.rgba(tint.r,tint.g,tint.b,.13))
                        g.addColorStop(.78,Qt.rgba(tint.r,tint.g,tint.b,.045))
                        g.addColorStop(1,Qt.rgba(tint.r,tint.g,tint.b,0))
                        c.fillStyle=g; c.fillRect(0,0,width,height)
                    }
                }
                Canvas {
                    id: disc
                    anchors.fill: parent
                    readonly property real illumination: orb.illumination
                    readonly property bool waxing: !!orb.position.waxing
                    readonly property color shadowTint: scene.skyState.top || "#14223f"
                    readonly property color lightTint: orb.lunar ? "#e4edff" : scene.mix("#fff7da", "#ffcf89", orb.warmth)
                    readonly property real night: scene.nightAmount
                    onIlluminationChanged: requestPaint()
                    onWaxingChanged: requestPaint()
                    onShadowTintChanged: requestPaint()
                    onLightTintChanged: requestPaint()
                    onNightChanged: requestPaint()
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                    onAvailableChanged: if (available) requestPaint()
                    onPaint: {
                        var c=getContext("2d"), r=width/2-1, cx=width/2, cy=height/2
                        c.clearRect(0,0,width,height)
                        if (r <= 0) return
                        c.save()
                        c.beginPath(); c.arc(cx,cy,r,0,Math.PI*2); c.closePath(); c.clip()
                        if (orb.lunar) {
                            // Restrained earthshine on the unlit side at night.
                            c.fillStyle=scene.mix(shadowTint,"#899dbc",night*.12)
                            c.fillRect(0,0,width,height)
                            if (illumination > .001) {
                                // The illuminated limb remains phase-correct;
                                // use the same path for the light and texture.
                                c.beginPath()
                                var side=waxing ? 1 : -1
                                for (var i=0;i<=48;i++) {
                                    var a=-Math.PI/2+i*Math.PI/48
                                    var px=cx+side*r*Math.cos(a), py=cy+r*Math.sin(a)
                                    if(i===0)c.moveTo(px,py);else c.lineTo(px,py)
                                }
                                for (var j=48;j>=0;j--) {
                                    var b=-Math.PI/2+j*Math.PI/48
                                    c.lineTo(cx+side*(1-2*illumination)*r*Math.cos(b),cy+r*Math.sin(b))
                                }
                                c.closePath(); c.clip()
                                var moonLight=c.createLinearGradient(0,0,width,height)
                                moonLight.addColorStop(0,"#f6f9ff")
                                moonLight.addColorStop(.55,lightTint)
                                moonLight.addColorStop(1,"#b7c9e6")
                                c.fillStyle=moonLight; c.fillRect(0,0,width,height)
                                // Fixed, subtle lunar markings, never randomized
                                // on a repaint and never drawn over the dark limb.
                                var markings=[[-.34,-.24,.23],[.25,-.31,.16],[.09,.29,.26],[-.44,.32,.11],[.42,.09,.13]]
                                c.fillStyle=Qt.rgba(.40,.49,.65,.11)
                                for (var k=0;k<markings.length;k++) {
                                    var m=markings[k]
                                    c.beginPath(); c.arc(cx+m[0]*r,cy+m[1]*r,m[2]*r,0,Math.PI*2); c.fill()
                                }
                            }
                        } else {
                            var sunlight=c.createRadialGradient(cx-r*.24,cy-r*.28,0,cx,cy,r)
                            sunlight.addColorStop(0,"#fffdf2")
                            sunlight.addColorStop(.68,lightTint)
                            sunlight.addColorStop(1,orb.glowTint)
                            c.fillStyle=sunlight; c.fillRect(0,0,width,height)
                        }
                        c.restore()
                    }
                }
            }
        }
        Repeater {
            model: 9
            Canvas {
                id: cloud
                required property int index
                readonly property var spec: (scene.atmospheric.cloudSprites || scene.clouds)[index] || ({})
                readonly property real depth: spec.depth || .65
                readonly property int form: spec.shape || 0
                readonly property color upperTint: scene.mix(scene.mix("#f5faff","#bbc6d3",scene.cover*.85),"#24314b",scene.nightAmount)
                readonly property color lowerTint: scene.mix(scene.mix("#b9d1e4","#718196",scene.cover*.85),"#0e182d",scene.nightAmount)
                width: Math.max(90,Math.min(280,scenery.width*.23))*(spec.scale || 1)
                height: width*.34
                x: scene.wrap((spec.x || 0)*(scenery.width+width)+scene.elapsed*scene.wind*(spec.speed || 1)*7,scenery.width+width)-width
                y: (spec.y || 0)*scenery.height
                opacity: index < scene.clouds.length ? depth*.74 : 0
                visible: opacity > 0
                Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 1000 } }
                onUpperTintChanged: requestPaint()
                onLowerTintChanged: requestPaint()
                onFormChanged: requestPaint()
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onPaint: {
                    var c=getContext("2d"); c.clearRect(0,0,width,height); c.save(); c.scale(width/200,height/68)
                    var g=c.createLinearGradient(0,0,0,68); g.addColorStop(0,upperTint); g.addColorStop(1,lowerTint)
                    c.fillStyle=g; c.beginPath(); c.moveTo(6,46)
                    c.bezierCurveTo(-3,24,17,14,39,21)
                    if(form===0) { c.bezierCurveTo(53,-5,84,-4,102,17); c.bezierCurveTo(119,1,149,10,153,29) }
                    else if(form===1) { c.bezierCurveTo(55,8,73,4,91,23); c.bezierCurveTo(110,-9,151,1,155,28) }
                    else { c.bezierCurveTo(47,-2,67,0,80,14); c.bezierCurveTo(104,4,130,17,151,29) }
                    c.bezierCurveTo(184,13,207,36,191,51); c.bezierCurveTo(177,64,39,67,12,56); c.bezierCurveTo(7,53,4,50,6,46); c.closePath(); c.fill(); c.restore()
                }
            }
        }
        Rectangle {
            anchors.fill: parent
            color: scene.skyState.dark ? "#56627b" : "#e0e7eb"
            opacity: (1-scene.visibilityFactor)*.38
            Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 1000 } }
        }
        // Independent rain/snow layers allow outgoing particles to fade
        // without changing their shape into the incoming precipitation.
        Repeater {
            model: 120
            Rectangle {
                id: drop
                required property int index
                readonly property bool snow: index >= 60
                readonly property int particle: index % 60
                readonly property bool wet: scene.atmospheric.precipitation === (snow ? "snow" : "rain")
                readonly property real velocity: snow ? 15+particle%7*3 : 125+particle%8*18
                width: snow ? 2+particle%3 : 1.2; height: snow ? width : 11+particle%5*2; radius: width/2
                color: snow ? "#ffffff" : scene.skyState.dark ? "#b3c9e8" : "#d8efff"
                rotation: snow ? 0 : scene.wind*16
                x: scene.wrap(particle*79.31+scene.elapsed*scene.wind*(snow ? 12 : 32),Math.max(1,scenery.width))
                y: scene.wrap(particle*47.73+scene.elapsed*velocity,Math.max(1,scenery.height+height))-height
                visible: opacity > 0
                opacity: wet && particle < (scene.atmospheric.intensity || 0)*60 ? (snow ? .68 : .38) : 0
                Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 1600 } }
            }
        }
        Canvas {
            anchors.fill: parent
            // No full-screen flashing. Opt-in, localized, gentle single pulse.
            visible: scene.lightning && scene.moving && !!scene.atmospheric.thunder
            opacity: visible ? Math.max(0,1-Math.abs(scene.elapsed%23-11.5)/.65)*.45 : 0
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: { var c=getContext("2d"); c.clearRect(0,0,width,height); c.strokeStyle="#eef1ff"; c.lineWidth=2; c.beginPath(); c.moveTo(width*.78,height*.12); c.lineTo(width*.73,height*.26); c.lineTo(width*.78,height*.25); c.lineTo(width*.69,height*.43); c.stroke() }
        }
    }
}
