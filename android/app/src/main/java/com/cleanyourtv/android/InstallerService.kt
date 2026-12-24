package com.cleanyourtv.android

import android.app.*
import android.content.Intent
import android.os.*
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.util.UUID
import java.security.MessageDigest
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

private val payloadDirectoryName = Regex("payload-[0-9a-f]{64}")

/** Called only by the single owner of an Android installer operation. */
internal fun preparePayload(filesDir: File, manifest: ByteArray, copy: (File) -> Unit): File {
    // Preview APKs may be reinstalled with the same versionCode.
    val digest = MessageDigest.getInstance("SHA-256").digest(manifest)
        .joinToString("") { "%02x".format(it) }
    val root = filesDir.canonicalFile
    val payload = File(root, "payload-$digest")
    check(payload.canonicalFile == payload)
    val ready = File(payload, ".ready")
    val manifestFile = File(payload, "payload.json")
    fun matchesManifest() = manifestFile.isFile && manifestFile.length() == manifest.size.toLong() &&
        manifestFile.readBytes().contentEquals(manifest)
    if (!ready.isFile || ready.length() != 5L || ready.readText() != "ready" || !matchesManifest()) {
        check(!payload.exists() || (payload.isDirectory && discardPayload(payload)))
        copy(payload)
        check(matchesManifest()) { "Extracted payload manifest does not match the APK" }
        ready.writeText("ready")
    }

    // Recovery uses saved receipts/capsules or original staging on the TV.
    // Neither holds a reference to an Android extraction directory.
    for (candidate in root.listFiles().orEmpty()) {
        if (candidate == payload || !payloadDirectoryName.matches(candidate.name)) continue
        try {
            if (candidate.isDirectory && candidate.canonicalFile == candidate) discardPayload(candidate)
        } catch (_: IOException) {
            // A failed cleanup leaves the ready payload usable and is retried next time.
        }
    }
    return payload
}

private fun discardPayload(directory: File): Boolean {
    // If deletion is interrupted, the old cache must not appear ready on downgrade.
    val ready = File(directory, ".ready")
    return (ready.delete() || !ready.exists()) && deletePayloadTree(directory)
}

private fun deletePayloadTree(path: File): Boolean {
    // Do not traverse links, even in a cached directory.
    if (path.isDirectory && path.canonicalFile == path) {
        val children = path.listFiles() ?: return false
        if (children.any { !deletePayloadTree(it) }) return false
    }
    return path.delete() || !path.exists()
}

/** Process-owned operation state; Activity recreation never restarts installation. */
object Operation {
    private val events = mutableListOf<String>()
    private val answers = LinkedBlockingQueue<Pair<String, String?>>()
    @Volatile var active = false
        private set
    @Volatile var listener: ((String) -> Unit)? = null
    private var promptId: String? = null

    @Synchronized fun begin(config: String): Boolean {
        if (active) return false
        active = true
        events.clear()
        answers.clear()
        promptId = null
        emit(JSONObject().put("kind", "started").put("config", JSONObject(config)).toString())
        return true
    }

    @Synchronized fun emit(event: String) {
        val parsed = JSONObject(event)
        val kind = parsed.optString("kind")
        val previousIndex = when (kind) {
            "stage" -> events.indexOfFirst { JSONObject(it).optString("kind") == "stage" }
            "check" -> events.indexOfFirst {
                val previous = JSONObject(it)
                previous.optString("kind") == "check" && previous.optString("checkId") == parsed.optString("checkId")
            }
            else -> -1
        }
        if (kind == "finished") {
            active = false
            promptId = null
        }
        if (previousIndex < 0) {
            events.add(event)
        } else if (kind != "stage" || parsed.getInt("stage") >= JSONObject(events[previousIndex]).getInt("stage")) {
            // The UI shows the furthest observed install stage, including after recreation.
            events[previousIndex] = event
        }
        if (events.size > 450) {
            // Keep started, stage, per-check results and the unanswered prompt during log overflow.
            val disposable = (1 until events.size).first {
                val saved = JSONObject(events[it])
                val savedKind = saved.optString("kind")
                saved.optString("id") != promptId && savedKind != "check" && savedKind != "stage"
            }
            events.removeAt(disposable)
        }
        listener?.invoke(event)
    }

    @Synchronized fun snapshot(): String = org.json.JSONArray(events).toString()

    fun request(event: String): String? {
        val id = UUID.randomUUID().toString()
        synchronized(this) { promptId = id }
        emit(JSONObject(event).put("id", id).toString())
        val deadline = System.nanoTime() + TimeUnit.MINUTES.toNanos(10)
        while (true) {
            val remaining = deadline - System.nanoTime()
            if (remaining <= 0) return null
            val answer = answers.poll(remaining, TimeUnit.NANOSECONDS) ?: return null
            if (answer.first == id) {
                synchronized(this) { promptId = null }
                emit(JSONObject().put("kind", "answered").put("id", id).toString())
                return answer.second
            }
        }
    }

    @Synchronized fun answer(id: String, value: String?) {
        if (id == promptId && active) answers.offer(id to value)
    }
}

class InstallerService : Service() {
    private var lastStartId = 0
    private var wakeLock: PowerManager.WakeLock? = null

    override fun onBind(intent: Intent?) = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        lastStartId = startId
        val config = intent?.getStringExtra("config") ?: return START_NOT_STICKY
        if (!Operation.begin(config)) return START_NOT_STICKY
        try {
            val selected = JSONObject(config).optString("language", "en")
            val configuration = android.content.res.Configuration(resources.configuration).apply {
                setLocale(java.util.Locale.forLanguageTag(selected))
            }
            val localized = createConfigurationContext(configuration)
            val notifications = getSystemService(NotificationManager::class.java)
            if (Build.VERSION.SDK_INT >= 26) {
                notifications.createNotificationChannel(NotificationChannel("installation", localized.getString(R.string.installation_channel), NotificationManager.IMPORTANCE_LOW))
            }
            val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)
            val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, "installation") else Notification.Builder(this)
            startForeground(1, builder.setSmallIcon(com.cleanyourtv.android.R.drawable.ic_cytv_notification)
                .setContentTitle("CYTV").setContentText(localized.getString(R.string.installation_progress))
                .setContentIntent(open).setOngoing(true).build())
            wakeLock = (getSystemService(POWER_SERVICE) as PowerManager)
                .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "CYTV:installation")
                .apply { acquire(TimeUnit.MINUTES.toMillis(25)) }
            Thread({ execute(config) }, "cytv-installer").start()
        } catch (error: Exception) {
            Operation.emit(JSONObject().put("kind", "error").put("text", error.javaClass.simpleName).toString())
            finish()
        }
        return START_NOT_STICKY
    }

    private fun execute(config: String) {
        var code = 2
        try {
            val python = androidPython(this)
            val manifest = assets.open("payload/payload.json").use { it.readBytes() }
            val payload = preparePayload(filesDir, manifest) { copyAsset("payload", it) }
            val request = JSONObject(config)
            val savedKey = getSharedPreferences("private", MODE_PRIVATE).getString("identity", "") ?: ""
            val identity = if (request.optBoolean("useImportedKey") && File(savedKey).isFile) savedKey else ""
            code = python.getModule("android_bridge").callAttr("run", config,
                File(filesDir, "profiles").absolutePath, payload.absolutePath, identity, Callbacks(deferCompletion = true)).toInt()
        } catch (error: Exception) {
            Operation.emit(JSONObject().put("kind", "error").put("text", error.javaClass.simpleName).toString())
        } finally {
            // Serialize service cleanup with onStartCommand before releasing ownership.
            Handler(Looper.getMainLooper()).post { finish(code) }
        }
    }

    private fun copyAsset(path: String, target: File) {
        val children = assets.list(path) ?: emptyArray()
        if (children.isNotEmpty()) {
            target.mkdirs()
            children.forEach { copyAsset("$path/$it", File(target, it)) }
        } else {
            target.parentFile?.mkdirs()
            assets.open(path).use { input -> target.outputStream().use { input.copyTo(it) } }
        }
    }

    class Callbacks(private val deferCompletion: Boolean = false) {
        fun emit(event: String) {
            if (deferCompletion && JSONObject(event).optString("kind") == "finished") return
            Operation.emit(event)
        }
        fun request(event: String): String? = Operation.request(event)
    }

    private fun finish(code: Int = 2) {
        if (wakeLock?.isHeld == true) wakeLock?.release()
        wakeLock = null
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelfResult(lastStartId)
        if (Operation.active) Operation.emit(JSONObject().put("kind", "finished").put("code", code).toString())
    }

    override fun onTimeout(startId: Int, fgsType: Int) {
        // The journal remains pending; never replay an install automatically.
        Operation.emit("{\"kind\":\"error\",\"text\":\"Android service timeout\"}")
        finish()
        android.os.Process.killProcess(android.os.Process.myPid())
    }
}
