import QtQuick 2.4
import WebOSCoreCompositor 1.0

Item {
    id: harness
    property int phase: 0
    property int stock: 0
    property int launches: 0
    property int ribbon: 0
    property int preparations: 0
    property bool payloadValid: true
    property bool wakeSeen: false
    property bool stockAllowsHome: true
    property int cancelled: 0
    property string token: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    property var lease: null
    property var home: null
    property var owned: [
        {file: Qt.resolvedUrl("wake.js").toString().slice(7), handler: "wake"},
        {file: Qt.resolvedUrl("ribbon.js").toString().slice(7), handler: "cytvC1HomeKey"}
    ]

    function mark(name) {
        Qt.createComponent(Qt.resolvedUrl(name + ".qml"))
    }

    function pair(key) {
        wakeSeen = false
        filter.handleKeyEvent(key, true, false)
        filter.handleKeyEvent(key, false, false)
    }

    function arm() {
        lease(JSON.stringify({
            returnValue: true, subscribed: true, backend: "c1-native-gate",
            routing: "compositor-keyfilter-v1", healthy: true, sequence: 1, token: token
        }))
    }

    KeyFilter {
        id: filter
        keyFilterFallback: "stockFallback"
        function stockFallback(key, pressed, autoRepeat) {
            harness.stock++
            return KeyPolicy.NotAccepted
        }
    }

    Component {
        id: timerFactory
        Timer { repeat: false }
    }

    QtObject {
        id: adapters
        readonly property QtObject access: QtObject {
            readonly property QtObject keyFilter: QtObject { property bool home: true }
            readonly property QtObject keyAction: QtObject { property bool launchApp: true }
        }
        readonly property QtObject modalAlert: QtObject { property bool visible: false }
        readonly property QtObject bootManager: QtObject { property bool bootFirstUse: false }
        readonly property QtObject systemPropertyService: QtObject { property bool powerOnlyMode: false }
        readonly property QtObject screenSaver: QtObject {
            function wakeUp() { harness.wakeSeen = true }
        }
        readonly property QtObject applicationManager: QtObject {
            function launch() { harness.payloadValid = false }
        }
        readonly property QtObject global: QtObject {
            function prepareToGoHome() { harness.preparations++ }
            function goHome(onVisible) {
                if (!harness.stockAllowsHome) return
                harness.ribbon++
                onVisible()
            }
        }
        readonly property QtObject genericTimer: QtObject {
            function set(milliseconds, callback) {
                var timer = timerFactory.createObject(harness, {interval: milliseconds})
                timer.triggered.connect(function () {
                    try { callback() } finally { timer.destroy() }
                })
                timer.start()
                return 1
            }
        }
        readonly property QtObject lunaCall: QtObject {
            function subscribe(service, method, payload, callback) {
                var request = JSON.parse(payload)
                harness.payloadValid = service === "com.webos.cleanyourtv.root.lease" &&
                    method === "/c1Lease" && request.subscribe === true &&
                    request.adapter === "embedded-keyfilter-v1"
                harness.lease = callback
                return 1
            }
            function unsubscribe(token) {
                if (token === 1) harness.cancelled++
            }
            function send(service, method, payload, callback) {
                var request = JSON.parse(payload)
                request.subscribe = false
                harness.payloadValid = harness.payloadValid && harness.wakeSeen && request.token === harness.token &&
                    service === "com.webos.cleanyourtv.root.lease" && method === "/c1Home"
                harness.home = callback
                harness.launches++
            }
        }
    }

    Timer {
        interval: 100; repeat: true; running: true
        onTriggered: {
            if (++harness.phase === 1) {
                filter.loadKeyFilters(harness.owned, adapters)
                harness.mark(harness.payloadValid && harness.lease !== null ? "attached" : "failed")
            } else if (harness.phase === 2) {
                harness.pair(Qt.Key_Super_L)
                harness.mark(harness.stock === 2 && harness.launches === 0 ? "unleased-stock" : "failed")
                harness.arm()
                adapters.modalAlert.visible = true
                harness.pair(Qt.Key_Super_L)
                adapters.modalAlert.visible = false
                harness.mark(harness.stock === 4 && harness.launches === 0 ? "modal-stock" : "failed")
                harness.stockAllowsHome = false
                harness.pair(Qt.Key_Super_L)
                harness.mark(harness.stock === 4 && harness.launches === 0 && harness.ribbon === 0 ? "ribbon-policy" : "failed")
                harness.stockAllowsHome = true
            } else if (harness.phase === 3) {
                harness.wakeSeen = false
                filter.handleKeyEvent(Qt.Key_Super_L, true, false)
                filter.handleKeyEvent(Qt.Key_Super_L, false, true)
                filter.handleKeyEvent(Qt.Key_Super_L, true, true)
                filter.handleKeyEvent(Qt.Key_Super_L, false, false)
                harness.home(JSON.stringify({
                    returnValue: true, backend: "c1-native-gate",
                    routing: "compositor-keyfilter-v1", token: harness.token
                }))
                harness.mark(harness.payloadValid && harness.stock === 4 && harness.launches === 1 && harness.ribbon === 1 ? "guarded-pair" : "failed")
                harness.pair(Qt.Key_VolumeUp)
                harness.mark(harness.stock === 6 ? "unrelated-stock" : "failed")
            } else if (harness.phase === 4) {
                harness.pair(Qt.Key_Super_L)
                harness.home('{"returnValue":false}')
                harness.home('{"returnValue":false}')
                harness.mark(harness.launches === 2 && harness.ribbon === 2 && harness.preparations === 3 && harness.cancelled === 1 ? "ribbon-fallback" : "failed")
                harness.pair(Qt.Key_Super_L)
                harness.mark(harness.stock === 8 && harness.launches === 2 ? "revoked-stock" : "failed")
                filter.loadKeyFilters(harness.owned.slice(0, 1), adapters)
            } else if (harness.phase === 5) {
                harness.pair(Qt.Key_Super_L)
                harness.mark(harness.stock === 10 && harness.launches === 2 ? "removed-stock" : "failed")
            } else {
                Qt.quit()
            }
        }
    }
}
