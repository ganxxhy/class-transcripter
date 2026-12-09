import QtQuick

// Shared, offline scene. Weather is data, never a network request.
Item {
    id: scene
    property var skyState: ({})
    property var weatherOverride: null
    property bool motion: true
    property bool lightning: true
    // A compact preview uses the same scene with a perceptual compensation.
    property bool compact: false
    property bool running: visible
    readonly property var atmospheric: weatherOverride || skyState.weather || ({})
    readonly property var bodies: skyState.celestial || ({})
    readonly property var clouds: atmospheric.clouds || []
    property real cover: atmospheric.cloudCover || 0
    Behavior on cover { enabled: scene.moving; NumberAnimation { duration: 1800 } }
    readonly property real visibilityFactor: atmospheric.visibility === undefined ? 1 : atmospheric.visibility
    // Illustrative setup and forced samples hold a random prevailing wind; the actual
    // offline daily simulation keeps its prevailing wind.
    readonly property bool illustrativeWind: !!skyState.preview || !!atmospheric.demoWind
    property real windClock: Date.now()/1000
    readonly property real wind: illustrativeWind ? demoWind(atmospheric.wind || 0,windClock,windHoldSeconds,windJitterSeconds) : (atmospheric.wind || 0)
    property real windTravel: 0
    readonly property real nightAmount: Math.max(0, Math.min(1, (4 - (skyState.altitude || 0))/18))
    readonly property bool moving: motion && running && visible
    property real elapsed: 0
    property real rainElapsed: 0
    property real rainHorizontalElapsed: 0
    // Positive wind moves particles to the right, like the clouds.
    readonly property real rainInclination: -wind*maxRainAngle
    readonly property real rainSlope: -Math.tan(rainInclination*Math.PI/180)
    readonly property bool storm: !!atmospheric.thunder && atmospheric.precipitation === "rain"
    property real stormStrength: storm ? 1 : 0
    Behavior on stormStrength { enabled: scene.moving; NumberAnimation { duration: 1200 } }
    // Cross-platform visual contract; tested against docs/sky.js.
    readonly property int normalRainCount: 190
    readonly property int stormRainCount: 380
    readonly property int rainReferenceArea: 540000
    readonly property int rainMaxArea: 8294400
    readonly property real baseRainSpeed: 660
    readonly property real stormSpeedMultiplier: 2.15
    readonly property real maxRainAngle: 14
    readonly property int windHoldSeconds: 90
    readonly property int windJitterSeconds: 30
    readonly property int snowCapacity: 60
    // Keep density proportional through a 4K logical-pixel surface.
    // The shared ceiling is only a guard for unusually large scenes.
    // Compact preview alone compensates for smaller streaks.
    readonly property real particleArea: Math.min(rainMaxArea/rainReferenceArea, Math.max(0, width*height/rainReferenceArea*(compact ? 1.15 : 1)))
    readonly property int rainCapacity: Math.ceil(particleArea*stormRainCount)
    readonly property real rainDensity: Math.round(particleArea*(normalRainCount + (stormRainCount-normalRainCount)*stormStrength))
    readonly property real activeRainCount: Math.round(particleArea*(normalRainCount*(atmospheric.intensity || 0)*(1-stormStrength)+stormRainCount*stormStrength))
    readonly property real activeSnowCount: Math.round(Math.min(1,Math.max(0,width*height/rainReferenceArea))*snowCapacity*(atmospheric.intensity || 0))
    readonly property real rainScale: compact ? .85 : 1
    readonly property real rainSpeed: 1 + (stormSpeedMultiplier-1)*stormStrength
    readonly property bool lightningAllowed: lightning && moving && storm
    property real nextStrikeMs: -1
    property real flashRemainingMs: 0
    property var strike: null
    // Shuffle horizontal sectors without repeating the previous sector at a cycle boundary.
    property var strikeSectors: []
    property int lastStrikeSector: -1
    onLightningAllowedChanged: {
        // Never resume an old flash or countdown after hiding or disabling effects.
        nextStrikeMs = -1
        flashRemainingMs = 0
        strike = null
        strikeSectors = []
        lastStrikeSector = -1
    }
    clip: true
    Accessible.ignored: true
    function mix(a,b,t) { a=Qt.color(a); b=Qt.color(b); return Qt.rgba(a.r+(b.r-a.r)*t,a.g+(b.g-a.g)*t,a.b+(b.b-a.b)*t,1) }
    // Randomized boundaries give 60–120 s holds; the wall clock
    // keeps every illustrative scene on the same schedule.
    function windRandom(slot, salt) {
        var x = (slot ^ salt) >>> 0
        x = Math.imul(x ^ (x >>> 16), 0x7feb352d)
        x = Math.imul(x ^ (x >>> 15), 0x846ca68b)
        return ((x ^ (x >>> 16)) >>> 0) / 4294967296
    }
    function demoWind(strength, seconds, period, jitter) {
        var slot = Math.floor(seconds/period)
        var boundary = slot*period + windRandom(slot, 0x51ed270b)*jitter
        if (seconds < boundary) slot -= 1
        return Math.abs(strength)*(2*windRandom(slot, 0x68bc21eb)-1)
    }
    function wrap(x,n) { return ((x%n)+n)%n }
    function strikeDelay(first, random) { return (first ? 2000 : 5000) + random()*(first ? 3000 : 10000) }
    function clamp(value, lower, upper) { return Math.max(lower,Math.min(upper,value)) }
    // Low-discrepancy positions fill the whole viewport from the first frame.
    // Every prefix remains distributed when density changes; no arithmetic
    // lattice tied to viewport dimensions or synchronized spawn bursts.
    function phase(index, base) {
        var n=index+1, factor=1/base, value=0
        while (n>0) {
            value+=(n%base)*factor
            n=Math.floor(n/base)
            factor/=base
        }
        return value
    }
    function sample(index, salt) {
        var v=Math.sin((index+1)*127.1+salt*311.7)*43758.5453
        return v-Math.floor(v)
    }
    function shuffledSectors(random, previous) {
        var result=[0,1,2,3,4]
        for (var i=result.length-1;i>0;i--) {
            var j=Math.floor(random()*(i+1)), tmp=result[i]
            result[i]=result[j]; result[j]=tmp
        }
        if (result[0]===previous) {
            var first=result[0]; result[0]=result[1]; result[1]=first
        }
        return result
    }
    // Normalized geometry generated once. Horizontal offsets scale with
    // height, so a wide preview does not produce unnaturally flat zigzags.
    function buildStrike(random, originX, originY) {
        var left=.025, right=.975
        var x=clamp(originX,left,right), y=clamp(originY,.035,.28)
        var aspect=Math.max(.15,Math.min(1.5,height/Math.max(1,width)))
        var length=Math.min(.96-y,compact ? .62+random()*.20 : .35+random()*.24)
        var count=5+Math.floor(random()*4)
        var points=[[x,y]], drift=(random()-.5)*length*.40*aspect
        for (var i=1;i<=count;i++) {
            var jitter=(random()-.5)*length*.30*aspect
            points.push([clamp(x+drift*i/count+jitter,left,right),y+length*i/count])
        }
        var joint=points[1+Math.floor(random()*(count-2))]
        var direction=random()<.5 ? -1 : 1
        if (joint[0]<.13) direction=1
        if (joint[0]>.87) direction=-1
        var reach=length*aspect
        var branch=[joint,
                    [clamp(joint[0]+direction*reach*(.15+random()*.10),left,right),Math.min(.97,joint[1]+length*.22)],
                    [clamp(joint[0]+direction*reach*(.30+random()*.12),left,right),Math.min(.99,joint[1]+length*.44)]]
        return {points:points,branch:branch,origin:[x,y]}
    }
    function newStrike() {
        if (!strikeSectors.length) strikeSectors=shuffledSectors(Math.random,lastStrikeSector)
        var sector=strikeSectors[0]
        strikeSectors=strikeSectors.slice(1)
        lastStrikeSector=sector
        // Five broad regions, visited in random order. The cards are not
        // allowed to constrain the geometry to a single narrow gutter.
        var x=.06+(sector+.18+Math.random()*.64)*.88/5
        var y=compact ? .045+Math.random()*.085 : .06+Math.random()*.18
        return buildStrike(Math.random,x,y)
    }
    Timer {
        id: weatherClock
        interval: scene.compact ? 16 : 33; repeat: true
        property real lastTick: 0
        onRunningChanged: lastTick = running ? Date.now() : 0
        running: scene.moving && (scene.clouds.length > 0 || (scene.atmospheric.precipitation || "none") !== "none" || scene.lightningAllowed)
        onTriggered: {
            var now=Date.now()
            var deltaMs=scene.clamp(now-lastTick,0,100)
            lastTick=now
            scene.windClock = now/1000
            scene.elapsed += deltaMs/1000
            scene.windTravel += deltaMs/1000*scene.wind
            // Integrate both axes: a change in wind or storm strength only
            // changes future motion, not the position accumulated so far.
            var step=deltaMs/1000*scene.rainSpeed
            scene.rainElapsed += step
            scene.rainHorizontalElapsed += step*scene.rainSlope
            if (!scene.lightningAllowed) return
            scene.flashRemainingMs = Math.max(0,scene.flashRemainingMs-deltaMs)
            if (scene.nextStrikeMs < 0) scene.nextStrikeMs=scene.strikeDelay(true,Math.random)
            else {
                scene.nextStrikeMs -= deltaMs
                if (scene.nextStrikeMs <= 0) {
                    scene.strike=scene.newStrike()
                    scene.flashRemainingMs=420
                    scene.nextStrikeMs=scene.strikeDelay(false,Math.random)
                }
            }
        }
    }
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
        // A broad, restrained light field behind the stars and celestial discs.
        // Move cached textures, not a full-screen Canvas on every timer tick.
        Repeater {
            model: 2
            Canvas {
                id: ambient
                required property int index
                readonly property bool lunar: index === 1
                readonly property var position: (lunar ? scene.bodies.moon : scene.bodies.sun) || ({})
                readonly property real altitude: position.altitude === undefined ? -90 : position.altitude
                readonly property real illumination: lunar ? Math.max(0, Math.min(1, position.illumination === undefined ? 0 : position.illumination)) : 1
                readonly property real warmth: Math.max(0, Math.min(1, (24-altitude)/24))
                readonly property color tint: lunar ? "#9ebde9" : scene.mix("#fff0ce", "#ffb078", warmth)
                readonly property real horizonLight: lunar ? Math.max(0, Math.min(1, (altitude+3)/6)) : Math.max(0, Math.min(1, (altitude+9)/12))
                objectName: lunar ? "moonAmbientLight" : "sunAmbientLight"
                width: Math.min(1000, scenery.width*.95, scenery.height*1.65)
                height: width*.78
                x: (position.x === undefined ? .5 : position.x)*scenery.width-width/2
                y: (position.y === undefined ? .76 : position.y)*scenery.height-height/2
                // Keep the palette readable and respect darkness, cloud and fog.
                opacity: horizonLight * (1-scene.cover*.8) * scene.visibilityFactor * (lunar ? .11*Math.sqrt(illumination)*scene.nightAmount : .13)
                visible: opacity > 0 && width > 0
                Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 850 } }
                onTintChanged: requestPaint()
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onAvailableChanged: if (available) requestPaint()
                onPaint: {
                    var c=getContext("2d")
                    c.clearRect(0,0,width,height)
                    if (width <= 0 || height <= 0) return
                    c.save(); c.scale(width,height)
                    var g=c.createRadialGradient(.5,.5,0,.5,.5,.5)
                    g.addColorStop(0,Qt.rgba(tint.r,tint.g,tint.b,1))
                    g.addColorStop(.32,Qt.rgba(tint.r,tint.g,tint.b,.65))
                    g.addColorStop(.68,Qt.rgba(tint.r,tint.g,tint.b,.20))
                    g.addColorStop(1,Qt.rgba(tint.r,tint.g,tint.b,0))
                    c.fillStyle=g; c.fillRect(0,0,1,1); c.restore()
                }
            }
        }
        Canvas {
            id: starField
            objectName: "skyStarField"
            anchors.fill: parent
            readonly property int starCount: Math.max(24, Math.min(120, Math.round(width*height/6200)))
            // Fixed normalized coordinates; resizing or refreshing the sky
            // never rerolls the stars. No separate animation timer.
            function sample(index, salt) {
                var v=Math.sin((index+1)*127.1+salt*311.7)*43758.5453
                return v-Math.floor(v)
            }
            opacity: (scene.skyState.stars || 0)*(1-scene.cover*.93)*scene.visibilityFactor
            visible: opacity > 0
            Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 700 } }
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onStarCountChanged: requestPaint()
            onAvailableChanged: if (available) requestPaint()
            onPaint: {
                var c=getContext("2d")
                c.clearRect(0,0,width,height)
                if (width <= 0 || height <= 0) return
                var scale=Math.max(.6,Math.min(1.2,Math.min(width/700,height/480)))
                for (var i=0;i<starCount;i++) {
                    var px=(.02+.96*sample(i,1))*width, py=(.025+.86*sample(i,2))*height
                    var bright=sample(i,3), radius=(.55+1.05*Math.pow(bright,3))*scale
                    var alpha=.30+.63*bright
                    if (bright > .92) {
                        var halo=radius*3.4
                        var g=c.createRadialGradient(px,py,0,px,py,halo)
                        g.addColorStop(0,Qt.rgba(.76,.87,1,.32))
                        g.addColorStop(1,Qt.rgba(.76,.87,1,0))
                        c.fillStyle=g; c.fillRect(px-halo,py-halo,halo*2,halo*2)
                    }
                    c.fillStyle=Qt.rgba(.89+.11*sample(i,4),.94,1,alpha)
                    c.beginPath(); c.arc(px,py,radius,0,Math.PI*2); c.fill()
                }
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
            id: cloudLayer
            model: 9
            Canvas {
                id: cloud
                required property int index
                objectName: "skyCloud-"+index
                readonly property var spec: (scene.atmospheric.cloudSprites || scene.clouds)[index] || ({})
                readonly property real depth: spec.depth || .65
                readonly property int form: spec.shape || 0
                readonly property real solarAltitude: scene.bodies.sun && scene.bodies.sun.altitude !== undefined ? scene.bodies.sun.altitude : -90
                readonly property real twilight: Math.max(0,1-Math.abs(solarAltitude-2)/18)*(1-scene.cover*.65)
                readonly property color upperTint: scene.mix(scene.mix(scene.mix(scene.mix("#f5faff","#b3c0d0",scene.cover*.85),"#ffd8bb",twilight*.45),"#354662",scene.nightAmount),"#36445a",scene.stormStrength*.48)
                readonly property color middleTint: scene.mix(scene.mix(scene.mix("#d4e4f0","#8999ad",scene.cover*.85),"#24334d",scene.nightAmount),"#27364b",scene.stormStrength*.48)
                readonly property color lowerTint: scene.mix(scene.mix(scene.mix("#9eb9d1","#617085",scene.cover*.85),"#121d32",scene.nightAmount),"#192638",scene.stormStrength*.48)
                width: Math.max(90,Math.min(280,scenery.width*.23))*(spec.scale || 1)
                height: width*.34
                x: scene.wrap((spec.x || 0)*(scenery.width+width)+scene.windTravel*(spec.speed || 1)*7,scenery.width+width)-width
                y: (spec.y || 0)*scenery.height
                // Keep the same deterministic sprite identities and count;
                // nearer, denser clouds have more visual weight.
                opacity: index < scene.clouds.length ? Math.min(.95,depth*(.72+.18*scene.cover)) : 0
                visible: opacity > 0
                Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 1000 } }
                onUpperTintChanged: requestPaint()
                onMiddleTintChanged: requestPaint()
                onLowerTintChanged: requestPaint()
                onFormChanged: requestPaint()
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onAvailableChanged: if (available) requestPaint()
                // The path is sampled in normalized sprite coordinates.
                function silhouette(c) {
                    c.beginPath(); c.moveTo(6,46)
                    c.bezierCurveTo(-3,24,17,14,39,21)
                    if(form===0) { c.bezierCurveTo(53,-5,84,-4,102,17); c.bezierCurveTo(119,1,149,10,153,29) }
                    else if(form===1) { c.bezierCurveTo(55,8,73,4,91,23); c.bezierCurveTo(110,-9,151,1,155,28) }
                    else { c.bezierCurveTo(47,-2,67,0,80,14); c.bezierCurveTo(104,4,130,17,151,29) }
                    c.bezierCurveTo(184,13,207,36,191,51); c.bezierCurveTo(177,64,39,67,12,56); c.bezierCurveTo(7,53,4,50,6,46); c.closePath()
                }
                function softLight(c, px, py, radius, tint, alpha) {
                    var g=c.createRadialGradient(px,py,0,px,py,radius)
                    g.addColorStop(0,Qt.rgba(tint.r,tint.g,tint.b,alpha))
                    g.addColorStop(.48,Qt.rgba(tint.r,tint.g,tint.b,alpha*.50))
                    g.addColorStop(1,Qt.rgba(tint.r,tint.g,tint.b,0))
                    c.fillStyle=g; c.fillRect(px-radius,py-radius,radius*2,radius*2)
                }
                onPaint: {
                    var c=getContext("2d"); c.clearRect(0,0,width,height)
                    if (width <= 0 || height <= 0) return
                    c.save(); c.scale(width/200,height/68)
                    silhouette(c)
                    var g=c.createLinearGradient(0,0,0,68)
                    g.addColorStop(0,upperTint); g.addColorStop(.38,upperTint)
                    g.addColorStop(.70,middleTint); g.addColorStop(1,lowerTint)
                    c.fillStyle=g; c.fill(); c.clip()
                    // Soft lobes and underside shading give a sense of volume
                    // without extra sprites, blur shaders, or per-frame paints.
                    var lobes=form===0 ? [[27,31,34],[69,18,44],[130,24,40],[171,38,30]] :
                        form===1 ? [[25,33,32],[67,25,38],[123,19,44],[166,36,34]] :
                        [[24,32,31],[57,17,39],[115,23,41],[169,39,33]]
                    for (var i=0;i<lobes.length;i++) {
                        var p=lobes[i]; softLight(c,p[0],p[1],p[2],upperTint,.46)
                    }
                    softLight(c,65,66,54,lowerTint,.39)
                    softLight(c,145,65,62,lowerTint,.46)
                    c.restore()
                }
            }
        }
        Rectangle {
            anchors.fill: parent
            color: scene.skyState.dark ? "#56627b" : "#e0e7eb"
            opacity: (1-scene.visibilityFactor)*.38
            Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 1000 } }
        }
        Canvas {
            id: lightningCanvas
            objectName: "skyLightning"
            anchors.fill: parent
            readonly property var strikeShape: scene.strike
            // One localized pulse, never a full-window flash. Only opacity
            // changes during the decay; the geometry is cached on the Canvas.
            opacity: scene.lightningAllowed ? .9*Math.pow(scene.flashRemainingMs/420,1.15) : 0
            visible: opacity > 0
            onStrikeShapeChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onAvailableChanged: if (available) requestPaint()
            function strokePath(c, points, thickness, tint) {
                if (!points || points.length<2) return
                c.beginPath(); c.moveTo(points[0][0]*width,points[0][1]*height)
                for (var i=1;i<points.length;i++) c.lineTo(points[i][0]*width,points[i][1]*height)
                c.lineWidth=thickness; c.strokeStyle=tint; c.stroke()
            }
            onPaint: {
                var c=getContext("2d"); c.clearRect(0,0,width,height)
                if (!strikeShape || width<=0 || height<=0) return
                var x=strikeShape.origin[0]*width, y=strikeShape.origin[1]*height
                var radius=Math.min(width*.18,height*.29)
                var glow=c.createRadialGradient(x,y,0,x,y,radius)
                glow.addColorStop(0,Qt.rgba(.82,.89,1,.48))
                glow.addColorStop(.4,Qt.rgba(.72,.83,1,.22))
                glow.addColorStop(1,Qt.rgba(.72,.83,1,0))
                c.fillStyle=glow; c.fillRect(x-radius,y-radius,radius*2,radius*2)
                var scale=scene.compact ? .88 : scene.clamp(Math.min(width/700,height/480),.75,1.25)
                c.lineJoin="round"; c.lineCap="round"
                strokePath(c,strikeShape.points,8*scale,Qt.rgba(.65,.78,1,.25))
                strokePath(c,strikeShape.branch,4*scale,Qt.rgba(.65,.78,1,.20))
                strokePath(c,strikeShape.points,3.0*scale,"#f1f5ff")
                strokePath(c,strikeShape.branch,1.25*scale,"#dce8ff")
            }
        }
        // Independent rain/snow layers allow outgoing particles to fade
        // without changing their shape into the incoming precipitation.
        Repeater {
            model: scene.rainCapacity + scene.snowCapacity
            Rectangle {
                id: drop
                required property int index
                readonly property bool snow: index < scene.snowCapacity
                readonly property int particle: snow ? index : index-scene.snowCapacity
                objectName: (snow ? "skySnow-" : "skyRain-")+particle
                readonly property bool wet: scene.atmospheric.precipitation === (snow ? "snow" : "rain")
                readonly property real initialX: scene.phase(particle,2)
                readonly property real initialY: scene.phase(particle,3)
                readonly property real velocity: snow ? 15+scene.sample(particle,7)*18 : scene.baseRainSpeed/(2.8+scene.sample(particle,6)*1.5)
                readonly property real inclination: scene.rainInclination
                readonly property real travel: snow ? scene.elapsed*velocity : scene.rainElapsed*velocity
                readonly property real horizontalTravel: snow ? scene.windTravel*12 : scene.rainHorizontalElapsed*velocity
                readonly property real margin: 24
                width: snow ? 2+Math.floor(scene.sample(particle,3)*3) : (.7+scene.sample(particle,4)*.65)*scene.rainScale
                height: snow ? width : (9+scene.sample(particle,5)*12)*scene.rainScale
                radius: width/2
                color: snow ? "#ffffff" : scene.skyState.dark ? "#b3c9e8" : "#42688f"
                rotation: snow ? 0 : inclination
                // Move in the same direction as the painted streak, even
                // while storm speed ramps. Extra margins hide wrap seams.
                x: visible ? scene.wrap(initialX*(scenery.width+2*margin)+horizontalTravel,Math.max(1,scenery.width+2*margin))-margin : 0
                y: visible ? scene.wrap(initialY*(scenery.height+(snow ? height : 2*margin))+travel,Math.max(1,scenery.height+(snow ? height : 2*margin)))-(snow ? height : margin) : 0
                visible: opacity > 0
                opacity: wet && particle < (snow ? scene.activeSnowCount : scene.activeRainCount) ? (snow ? .68 : (.28+scene.sample(particle,8)*.42)*(scene.skyState.dark ? .75+.20*scene.stormStrength : .85+.10*scene.stormStrength)) : 0
                Behavior on opacity { enabled: scene.moving; NumberAnimation { duration: 1600 } }
            }
        }
    }
}
