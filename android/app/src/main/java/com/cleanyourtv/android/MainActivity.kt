package com.cleanyourtv.android

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.*
import android.webkit.*
import android.widget.FrameLayout
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.File
import java.net.Inet4Address
import java.util.UUID

internal fun androidPython(context: Context): Python = synchronized(Python::class.java) {
    if (!Python.isStarted()) Python.start(AndroidPlatform(context.applicationContext))
    Python.getInstance()
}

/** Requests and completions run on the UI thread; only the bounded SSDP query runs on a worker. */
internal class TvDiscovery(
    private val scan: () -> JSONArray,
    private val post: (() -> Unit) -> Unit,
    private val emit: (String) -> Unit
) {
    private val validId = Regex("[A-Za-z0-9_-]{1,64}")
    private var latestRequest: String? = null
    private var closed = false

    fun request(id: String) {
        if (closed || !validId.matches(id)) return
        val running = latestRequest != null
        latestRequest = id
        if (running) return
        Thread({
            val devices = try { scan() } catch (_: Exception) { null }
            post {
                val requestId = latestRequest
                latestRequest = null
                if (requestId != null && requestId != id) {
                    // The new request may be on a different network.
                    request(requestId)
                } else if (requestId == id) {
                    emit(JSONObject().put("kind", "discovery").put("requestId", requestId)
                        .put("devices", devices ?: JSONArray()).put("failed", devices == null).toString())
                }
            }
        }, "cytv-discovery").start()
    }

    fun close() {
        closed = true
        latestRequest = null
    }
}

internal fun inspectionResult(config: String, inspect: () -> String): String {
    return try {
        require(config.length <= 4096)
        inspect()
    } catch (_: Exception) {
        val host = try { JSONObject(config).optString("host") } catch (_: Exception) { "" }
        JSONObject().put("kind", "inspection-error").put("host", host).toString()
    }
}

class MainActivity : Activity() {
    private lateinit var web: WebView
    private val operationListener: (String) -> Unit = ::queueEvent
    private fun queueEvent(event: String) {
        ui.post { if (!isDestroyed && Operation.listener === operationListener) emit(event) }
    }
    private var attached = false
    private val ui = Handler(Looper.getMainLooper())
    @Volatile private var inspecting = false
    private val projectUrl = "https://github.com/Razdva122/clean-your-tv-lg-webos"
    private val privacyGuide = Regex("""https://github\.com/Razdva122/clean-your-tv-lg-webos/blob/release/next/docs/PRIVACY(?:\.ru)?\.md#[a-z-]+""")
    private val discovery = TvDiscovery(::discoverTvs, { ui.post(it) }, ::emit)
    private val entry = "file:///android_asset/ui/index.html"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val frame = FrameLayout(this)
        frame.setBackgroundColor(Color.rgb(29, 28, 26))
        web = WebView(this)
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
        frame.addView(web)
        setContentView(frame)
        if (Build.VERSION.SDK_INT >= 30) window.setDecorFitsSystemWindows(false)
        if (Build.VERSION.SDK_INT >= 33) {
            onBackInvokedDispatcher.registerOnBackInvokedCallback(0) {
                web.evaluateJavascript("window.goBack && window.goBack()", null)
            }
        }
        frame.setOnApplyWindowInsetsListener { view, insets ->
            if (Build.VERSION.SDK_INT >= 30) {
                val bars = insets.getInsets(android.view.WindowInsets.Type.systemBars() or android.view.WindowInsets.Type.ime())
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            }
            insets
        }
        web.setBackgroundColor(Color.rgb(29, 28, 26))
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            javaScriptCanOpenWindowsAutomatically = false
            setSupportMultipleWindows(false)
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
        }
        web.addJavascriptInterface(Bridge(), "CYTV")
        web.webViewClient = object : WebViewClient() {
            override fun onPageFinished(view: WebView?, url: String?) {
                // Android 7 can have an old, never-updated WebView. Show a useful
                // native message instead of leaving a blank page on syntax errors.
                web.evaluateJavascript("typeof Array.prototype.at === 'function' && typeof HTMLDialogElement !== 'undefined' && typeof CSS !== 'undefined' && CSS.supports('height', '100dvh')") { supported ->
                    if (supported != "true" && !isDestroyed) {
                        android.app.AlertDialog.Builder(this@MainActivity)
                            .setTitle("CYTV / WebView")
                            .setMessage(getString(R.string.webview_update))
                            .setPositiveButton("OK") { _, _ -> finish() }
                            .setCancelable(false).show()
                    }
                }
            }
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val url = request?.url ?: return true
                if (request.isForMainFrame && request.hasGesture() &&
                    (url.toString() == projectUrl || privacyGuide.matches(url.toString()))) {
                    try {
                        startActivity(Intent(Intent.ACTION_VIEW, url))
                    } catch (_: android.content.ActivityNotFoundException) {
                        android.app.AlertDialog.Builder(this@MainActivity)
                            .setMessage(url.toString()).setPositiveButton(android.R.string.ok, null).show()
                    }
                }
                return url.toString() != entry
            }
            override fun shouldInterceptRequest(view: WebView?, request: WebResourceRequest?): WebResourceResponse? {
                val url = request?.url.toString()
                if (url.startsWith("file:///android_asset/ui/")) return null
                return WebResourceResponse("text/plain", "utf-8", ByteArrayInputStream(ByteArray(0)))
            }
        }
        web.loadUrl(entry)
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 7)
        }
    }

    override fun onResume() {
        super.onResume()
        if (Operation.listener !== operationListener) {
            Operation.listener = operationListener
            // A different window received events. Rebuild from the process snapshot.
            if (attached) web.reload()
            attached = true
        }
    }

    private fun emit(event: String) {
        web.evaluateJavascript("window.receiveNative && window.receiveNative($event)", null)
    }

    private fun discoverTvs(): JSONArray {
        check(!Operation.active)
        val connectivity = checkNotNull(getSystemService(ConnectivityManager::class.java))
        val addresses = mutableSetOf<String>()
        for (network in connectivity.allNetworks) {
            val caps = connectivity.getNetworkCapabilities(network) ?: continue
            if (!caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)) continue
            if (!caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) &&
                !caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)) continue
            for (link in connectivity.getLinkProperties(network)?.linkAddresses.orEmpty()) {
                (link.address as? Inet4Address)?.hostAddress?.let { addresses.add(it) }
            }
        }
        val bridge = androidPython(this).getModule("android_bridge")
        return JSONArray(bridge.callAttr("discover_tvs", JSONArray(addresses).toString()).toString())
    }

    inner class Bridge {
        @JavascriptInterface fun discover(requestId: String?) {
            if (requestId == null) return
            ui.post { discovery.request(requestId) }
        }
        @JavascriptInterface fun inspect(config: String) {
            synchronized(this@MainActivity) {
                if (inspecting || Operation.active) return
                inspecting = true
            }
            Thread({
                val event = try {
                    inspectionResult(config) {
                        androidPython(this@MainActivity).getModule("android_bridge")
                            .callAttr("inspect_connection", config).toString()
                    }
                } finally { inspecting = false }
                ui.post { if (!isDestroyed) emit(event) }
            }, "cytv-inspect").start()
        }
        @JavascriptInterface fun snapshot(): String = Operation.snapshot()
        @JavascriptInterface fun hasKey(): Boolean = File(getSharedPreferences("private", MODE_PRIVATE).getString("identity", "") ?: "").isFile
        @JavascriptInterface fun start(config: String) {
            if (Operation.active) return
            // Limit and rebuild input; no filesystem paths or secrets cross this bridge.
            try {
                require(config.length <= 4096)
                val raw = JSONObject(config)
                val clean = JSONObject()
                for (key in arrayOf("host", "edition", "port", "language", "action", "useImportedKey", "connection", "root_variant")) {
                    if (raw.has(key)) clean.put(key, raw.get(key))
                }
                require(clean.optString("action") in arrayOf("install", "status", "doctor", "home-diagnostics", "recover", "restore", "uninstall"))
                ui.post {
                    val intent = Intent(this@MainActivity, InstallerService::class.java).putExtra("config", clean.toString())
                    if (Build.VERSION.SDK_INT >= 26) startForegroundService(intent) else startService(intent)
                }
            } catch (_: Exception) { ui.post { emit("{\"kind\":\"error\",\"text\":\"Invalid request\"}") } }
        }
        @JavascriptInterface fun saveReport() {
            ui.post {
                if (Operation.active) return@post
                try {
                    val report = checkNotNull(diagnosticReport())
                    startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                        addCategory(Intent.CATEGORY_OPENABLE)
                        type = "application/json"
                        putExtra(Intent.EXTRA_TITLE, report.name)
                    }, 9)
                } catch (_: Exception) { emit("{\"kind\":\"report-error\"}") }
            }
        }
        @JavascriptInterface fun answer(json: String) {
            val answer = JSONObject(json)
            Operation.answer(answer.getString("id"), if (answer.isNull("value")) null else answer.getString("value"))
        }
        @JavascriptInterface fun importKey() {
            if (!Operation.active) ui.post {
                startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "*/*"
                }, 8)
            }
        }
    }

    private fun diagnosticReport(): File? {
        val events = JSONArray(Operation.snapshot())
        for (i in events.length() - 1 downTo 0) {
            val event = JSONObject(events.getString(i))
            if (event.optString("kind") != "report-ready") continue
            val name = event.optString("name")
            if (!Regex("diagnostic-[a-f0-9]{12}\\.json").matches(name)) return null
            val directory = File(filesDir, "profiles/reports").canonicalFile
            val report = File(directory, name).canonicalFile
            return report.takeIf { it.parentFile == directory && it.isFile && it.length() <= 1048576 }
        }
        return null
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 9) {
            if (resultCode != RESULT_OK) return
            try {
                val report = diagnosticReport() ?: return
                val uri = data?.data ?: return
                contentResolver.openOutputStream(uri)?.use { output -> report.inputStream().use { it.copyTo(output) } }
                    ?: throw IllegalStateException("No output stream")
                emit("{\"kind\":\"report-saved\"}")
            } catch (_: Exception) { emit("{\"kind\":\"report-error\"}") }
            return
        }
        if (requestCode != 8 || resultCode != RESULT_OK || Operation.active) return
        try {
            val uri = data?.data ?: return
            val bytes = contentResolver.openInputStream(uri)?.use { it.readBytesBounded(65536) } ?: return
            require(bytes.isNotEmpty())
            val folder = File(filesDir, "identities").apply { mkdirs() }
            val file = File(folder, "key-${UUID.randomUUID()}")
            file.writeBytes(bytes)
            getSharedPreferences("private", MODE_PRIVATE).edit().putString("identity", file.absolutePath).apply()
            emit("{\"kind\":\"key-imported\"}")
        } catch (_: Exception) { emit("{\"kind\":\"key-error\"}") }
    }

    private fun java.io.InputStream.readBytesBounded(limit: Int): ByteArray {
        val result = java.io.ByteArrayOutputStream()
        val buffer = ByteArray(4096)
        while (true) {
            val count = read(buffer)
            if (count < 0) break
            require(result.size() + count <= limit)
            result.write(buffer, 0, count)
        }
        return result.toByteArray()
    }

    override fun onBackPressed() { web.evaluateJavascript("window.goBack && window.goBack()", null) }
    override fun onDestroy() {
        discovery.close()
        if (Operation.listener === operationListener) Operation.listener = null
        web.removeJavascriptInterface("CYTV")
        web.destroy()
        super.onDestroy()
    }
}
