package com.clapslide.remote

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothClass
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.util.Log
import android.view.KeyEvent
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.MultiFormatReader
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStream
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicReference
import kotlin.math.abs
import kotlin.math.sqrt

// Stockholm Editorial / Braun Hardware Design Tokens
private val Vermilion = Color(0xFFD14325)
private val VermilionDark = Color(0xFFB2351A)
private val Sage = Color(0xFF2C6E49)

private data class Palette(
    val bg: Color,
    val card: Color,
    val stone: Color,
    val ink: Color,
    val muted: Color,
    val border: Color,
)

private val LightPalette = Palette(
    bg = Color(0xFFF5F1E8),
    card = Color(0xFFFFFDFA),
    stone = Color(0xFFECE6D9),
    ink = Color(0xFF181715),
    muted = Color(0xFF6C665C),
    border = Color(0xFFD5CDBE),
)

private val DarkPalette = Palette(
    bg = Color(0xFF000000),
    card = Color(0xFF181818),
    stone = Color(0xFF1F1F1F),
    ink = Color(0xFFFFFFFF),
    muted = Color(0xFF9B9B9B),
    border = Color(0xFF313131),
)

private data class BtDeviceItem(val name: String, val mac: String, val bonded: Boolean)

class MainActivity : ComponentActivity(), SensorEventListener {

    private val btWriteExec = Executors.newSingleThreadExecutor()
    private var btSocket: BluetoothSocket? = null
    private var btOut: OutputStream? = null
    private var btReaderThread: Thread? = null

    private val pendingLaser = AtomicReference<Triple<Float, Float, Boolean>?>(null)
    private val laserBusy = AtomicBoolean(false)
    private var lastLaserSentMs = 0L

    private var sensorManager: SensorManager? = null
    private var accelerometer: Sensor? = null
    private var lastShakeMs = 0L

    // Observable UI state
    private var connected by mutableStateOf(false)
    private var showScanner by mutableStateOf(false)

    private var btMac by mutableStateOf("")
    private var btChannel by mutableIntStateOf(4)
    private var btToken by mutableStateOf("")
    private var btDevices by mutableStateOf<List<BtDeviceItem>>(emptyList())
    private var scanningBt by mutableStateOf(false)
    private var statusMessage by mutableStateOf("Searching for PC running ClapSlide…")
    private val probeExec = Executors.newSingleThreadExecutor()
    private val watchdogExec = Executors.newScheduledThreadPool(1)
    private val discoveredCandidates = java.util.concurrent.ConcurrentHashMap<String, BluetoothDevice>()

    private fun isCandidatePc(dev: BluetoothDevice): Boolean {
        val major = try { dev.bluetoothClass?.majorDeviceClass } catch (_: Exception) { null }
        return when (major) {
            BluetoothClass.Device.Major.AUDIO_VIDEO,
            BluetoothClass.Device.Major.PHONE,
            BluetoothClass.Device.Major.WEARABLE,
            BluetoothClass.Device.Major.HEALTH,
            BluetoothClass.Device.Major.PERIPHERAL,
            BluetoothClass.Device.Major.IMAGING,
            BluetoothClass.Device.Major.TOY -> false
            else -> true
        }
    }

    private val btDiscoveryReceiver = object : BroadcastReceiver() {
        @SuppressLint("MissingPermission")
        override fun onReceive(context: Context?, intent: Intent?) {
            when (intent?.action) {
                BluetoothDevice.ACTION_FOUND -> {
                    val dev: BluetoothDevice? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                        intent.getParcelableExtra(BluetoothDevice.EXTRA_DEVICE, BluetoothDevice::class.java)
                    } else {
                        @Suppress("DEPRECATION")
                        intent.getParcelableExtra(BluetoothDevice.EXTRA_DEVICE)
                    }
                    val mac = dev?.address?.uppercase()?.trim().orEmpty()
                    if (dev != null && mac.isNotEmpty() && isCandidatePc(dev)) {
                        discoveredCandidates[mac] = dev
                    }
                }
                BluetoothAdapter.ACTION_DISCOVERY_FINISHED -> {
                    val adapter = (getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
                    val extras = discoveredCandidates.values.toList()
                    discoveredCandidates.clear()
                    if (adapter == null || extras.isEmpty()) {
                        scanningBt = false
                        if (btDevices.isEmpty()) {
                            statusMessage = "No PC running ClapSlide found. Open ClapSlide on PC."
                        }
                    } else {
                        probeCandidates(adapter, extras)
                    }
                }
            }
        }
    }

    private val pointerStyles = listOf("Spotlight", "Comet", "Target", "Ring", "Arrow")
    private var pointerIdx by mutableIntStateOf(0)

    private var currentSlide by mutableIntStateOf(0)
    private var totalSlides by mutableIntStateOf(0)
    private var deckName by mutableStateOf("")

    private var darkMode by mutableStateOf(true)
    private var vibrateEnabled by mutableStateOf(true)
    private var shakeEnabled by mutableStateOf(true)
    private var volumeKeysEnabled by mutableStateOf(true)
    private var camGestureEnabled by mutableStateOf(false)
    private var lastActionLabel by mutableStateOf("Bluetooth Ready")

    private var pendingPermAction: (() -> Unit)? = null
    private val permLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { results ->
        if (results.values.all { it }) {
            pendingPermAction?.invoke()
        } else {
            statusMessage = "Camera / Bluetooth permission required."
        }
        pendingPermAction = null
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        val prefs = getSharedPreferences("clapslide_bt", Context.MODE_PRIVATE)
        btMac = prefs.getString("bt_mac", btMac) ?: btMac
        btChannel = prefs.getInt("bt_ch", btChannel)
        darkMode = prefs.getBoolean("dark_mode", true)
        vibrateEnabled = prefs.getBoolean("vib_on", true)
        shakeEnabled = prefs.getBoolean("shake_on", true)
        volumeKeysEnabled = prefs.getBoolean("vol_on", true)

        sensorManager = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        accelerometer = sensorManager?.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)

        val filter = IntentFilter().apply {
            addAction(BluetoothDevice.ACTION_FOUND)
            addAction(BluetoothAdapter.ACTION_DISCOVERY_FINISHED)
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            registerReceiver(btDiscoveryReceiver, filter, Context.RECEIVER_EXPORTED)
        } else {
            registerReceiver(btDiscoveryReceiver, filter)
        }
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S ||
            ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED
        ) {
            refreshBluetoothDevices(scanNearby = false)
        }

        setContent {
            val pal = if (darkMode) DarkPalette else LightPalette

            Surface(modifier = Modifier.fillMaxSize(), color = pal.bg) {
                val screenKey = when {
                    showScanner -> "scan"
                    !connected -> "connect"
                    else -> "remote"
                }
                AnimatedContent(
                    targetState = screenKey,
                    transitionSpec = {
                        (fadeIn(tween(320)) + slideInVertically(tween(320)) { it / 16 }) togetherWith
                            (fadeOut(tween(200)) + slideOutVertically(tween(200)) { -it / 24 })
                    },
                    label = "screenSwitch",
                ) { target ->
                    when (target) {
                        "scan" -> {
                            BackHandler { showScanner = false }
                            QrScannerScreen(
                                pal = pal,
                                onScanned = { payload ->
                                    showScanner = false
                                    handleScannedQr(payload)
                                },
                                onClose = { showScanner = false },
                            )
                        }
                        "connect" -> {
                            ConnectBluetoothScreen(
                                pal = pal,
                                devices = btDevices,
                                scanning = scanningBt,
                                status = statusMessage,
                                darkMode = darkMode,
                                onScanQr = { ensureCameraAndScan() },
                                onScanDevices = { refreshBluetoothDevices(scanNearby = true) },
                                onSelectDevice = { item ->
                                    btMac = item.mac
                                    ensureBtAndConnect(useToken = false)
                                },
                                onToggleDark = { toggleDark() },
                            )
                        }
                        else -> {
                            RemoteScreen(
                                pal = pal,
                                currentSlide = currentSlide,
                                totalSlides = totalSlides,
                                deckName = deckName,
                                lastAction = lastActionLabel,
                                darkMode = darkMode,
                                vibrateOn = vibrateEnabled,
                                shakeOn = shakeEnabled,
                                volumeOn = volumeKeysEnabled,
                                camOn = camGestureEnabled,
                                onToggleDark = { toggleDark() },
                                onToggleVib = { vibrateEnabled = !vibrateEnabled; savePref("vib_on", vibrateEnabled) },
                                onToggleShake = { shakeEnabled = !shakeEnabled; savePref("shake_on", shakeEnabled) },
                                onToggleVol = { volumeKeysEnabled = !volumeKeysEnabled; savePref("vol_on", volumeKeysEnabled) },
                                onToggleCam = { toggleCamGesture() },
                                onCommand = { act, src -> sendCommand(act, src) },
                                onCyclePointer = {
                                    pointerIdx = (pointerIdx + 1) % pointerStyles.size
                                    sendCommand("ptr:${pointerStyles[pointerIdx]}", "Pointer")
                                },
                                pointerStyle = pointerStyles[pointerIdx],
                                onLaser = { x, y, active -> sendLaser(x, y, active) },
                                onDisconnect = { disconnectBt("Disconnected.") },
                            )
                        }
                    }
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        accelerometer?.let {
            sensorManager?.registerListener(this, it, SensorManager.SENSOR_DELAY_UI)
        }
    }

    override fun onPause() {
        super.onPause()
        sensorManager?.unregisterListener(this)
    }

    override fun onDestroy() {
        super.onDestroy()
        try { unregisterReceiver(btDiscoveryReceiver) } catch (_: Exception) {}
        disconnectBt("")
        btWriteExec.shutdownNow()
        probeExec.shutdownNow()
        watchdogExec.shutdownNow()
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        if (connected && volumeKeysEnabled) {
            when (keyCode) {
                KeyEvent.KEYCODE_VOLUME_UP -> {
                    sendCommand("next", "Vol Up")
                    return true
                }
                KeyEvent.KEYCODE_VOLUME_DOWN -> {
                    sendCommand("previous", "Vol Down")
                    return true
                }
            }
        }
        return super.onKeyDown(keyCode, event)
    }

    override fun onSensorChanged(event: SensorEvent?) {
        if (!connected || !shakeEnabled || event == null) return
        val x = event.values[0]
        val y = event.values[1]
        val z = event.values[2]
        val gForce = sqrt((x * x + y * y + z * z).toDouble()) / SensorManager.GRAVITY_EARTH
        val now = System.currentTimeMillis()
        if (gForce > 2.35 && now - lastShakeMs > 1400L) {
            lastShakeMs = now
            buzz(double = true)
            sendCommand("first", "Shake")
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit

    private fun handleScannedQr(raw: String) {
        try {
            val uri = Uri.parse(raw.trim())
            val mac = uri.getQueryParameter("mac")?.uppercase()?.trim()
            val ch = uri.getQueryParameter("ch")?.toIntOrNull() ?: 4
            val tok = uri.getQueryParameter("t").orEmpty()
            if (!mac.isNullOrBlank() && tok.isNotBlank()) {
                btMac = mac
                btChannel = ch
                btToken = tok
                statusMessage = "QR scanned! Connecting via Bluetooth…"
                buzz(double = false)
                ensureBtAndConnect(useToken = true)
            } else {
                statusMessage = "Invalid ClapSlide Bluetooth QR."
            }
        } catch (_: Exception) {
            statusMessage = "Could not parse QR code."
        }
    }

    private fun ensureCameraAndScan() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            showScanner = true
        } else {
            pendingPermAction = { showScanner = true }
            permLauncher.launch(arrayOf(Manifest.permission.CAMERA))
        }
    }

    private fun toggleCamGesture() {
        if (camGestureEnabled) {
            camGestureEnabled = false
            return
        }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            camGestureEnabled = true
        } else {
            pendingPermAction = { camGestureEnabled = true }
            permLauncher.launch(arrayOf(Manifest.permission.CAMERA))
        }
    }

    @SuppressLint("MissingPermission")
    private fun probeCandidates(
        adapter: BluetoothAdapter,
        candidates: List<BluetoothDevice>,
        onAllDone: (() -> Unit)? = null,
    ) {
        if (candidates.isEmpty()) {
            scanningBt = false
            onAllDone?.invoke()
            return
        }
        try { if (adapter.isDiscovering) adapter.cancelDiscovery() } catch (_: Exception) {}
        probeExec.execute {
            for (dev in candidates) {
                var sock: BluetoothSocket? = null
                var killer: java.util.concurrent.ScheduledFuture<*>? = null
                try {
                    Log.d("ClapSlideBT", "Probing ${dev.name} (${dev.address}) class=${dev.bluetoothClass?.majorDeviceClass}")
                    val m = dev.javaClass.getMethod("createInsecureRfcommSocket", Int::class.javaPrimitiveType)
                    sock = m.invoke(dev, btChannel) as BluetoothSocket
                    val sRef = sock
                    killer = watchdogExec.schedule(
                        {
                            Log.d("ClapSlideBT", "Watchdog timeout for ${dev.address}")
                            try { sRef.close() } catch (_: Exception) {}
                        },
                        6000,
                        java.util.concurrent.TimeUnit.MILLISECONDS,
                    )
                    sock.connect()
                    killer.cancel(false)
                    val out = sock.outputStream
                    out.write("PING\n".toByteArray(Charsets.UTF_8))
                    out.flush()
                    val reader = BufferedReader(InputStreamReader(sock.inputStream))
                    val resp = reader.readLine()?.trim().orEmpty()
                    Log.d("ClapSlideBT", "Probe resp from ${dev.address}: $resp")
                    if (resp.startsWith("OK CLAPSLIDE")) {
                        val pcName = resp.removePrefix("OK CLAPSLIDE").trim()
                            .ifBlank { try { dev.name } catch (_: Exception) { null } ?: "ClapSlide PC" }
                        val mac = dev.address.uppercase()
                        val item = BtDeviceItem(
                            name = pcName,
                            mac = mac,
                            bonded = dev.bondState == BluetoothDevice.BOND_BONDED,
                        )
                        runOnUiThread {
                            if (btDevices.none { it.mac == mac }) {
                                btDevices = btDevices + item
                            }
                            statusMessage = "Tap your ClapSlide PC to connect"
                        }
                    }
                } catch (e: Exception) {
                    Log.d("ClapSlideBT", "Probe failed for ${dev.address}: ${e.javaClass.simpleName}: ${e.message}")
                } finally {
                    killer?.cancel(false)
                    try { sock?.close() } catch (_: Exception) {}
                }
            }
            runOnUiThread {
                if (onAllDone != null) {
                    onAllDone.invoke()
                } else {
                    scanningBt = false
                    if (btDevices.isEmpty()) {
                        statusMessage = "No PC running ClapSlide found. Open ClapSlide on PC."
                    }
                }
            }
        }
    }

    @SuppressLint("MissingPermission")
    private fun refreshBluetoothDevices(scanNearby: Boolean) {
        val needed = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_CONNECT)
            }
            if (scanNearby && ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_SCAN) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_SCAN)
            }
        }
        if (needed.isNotEmpty()) {
            pendingPermAction = { refreshBluetoothDevices(scanNearby) }
            permLauncher.launch(needed.toTypedArray())
            return
        }
        val adapter = (getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
        if (adapter == null || !adapter.isEnabled) {
            statusMessage = "Turn ON Bluetooth on your phone first."
            return
        }
        btDevices = emptyList()
        discoveredCandidates.clear()
        scanningBt = true
        statusMessage = "Searching for PC running ClapSlide…"
        val lastMac = getSharedPreferences("clapslide_bt", Context.MODE_PRIVATE).getString("bt_mac", "")?.uppercase().orEmpty()
        val candidates = adapter.bondedDevices.orEmpty()
            .filter { isCandidatePc(it) || it.address.equals(lastMac, ignoreCase = true) }
            .sortedWith(
                compareByDescending<BluetoothDevice> { it.address.equals(lastMac, ignoreCase = true) }
                    .thenByDescending {
                        try { it.bluetoothClass?.majorDeviceClass == BluetoothClass.Device.Major.COMPUTER } catch (_: Exception) { false }
                    }
            )
        probeCandidates(adapter, candidates) {
            if (btDevices.isEmpty() && scanNearby) {
                try {
                    if (adapter.isDiscovering) adapter.cancelDiscovery()
                    if (!adapter.startDiscovery()) {
                        scanningBt = false
                        statusMessage = "No PC running ClapSlide found. Open ClapSlide on PC."
                    }
                } catch (_: Exception) {
                    scanningBt = false
                    statusMessage = "No PC running ClapSlide found. Open ClapSlide on PC."
                }
            } else {
                scanningBt = false
                if (btDevices.isEmpty()) {
                    statusMessage = "No PC running ClapSlide found. Open ClapSlide on PC & tap SCAN."
                }
            }
        }
    }

    private fun ensureBtAndConnect(useToken: Boolean) {
        val needed = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_CONNECT)
            }
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_SCAN) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_SCAN)
            }
        }
        if (needed.isEmpty()) {
            connectBluetooth(useToken)
        } else {
            pendingPermAction = { connectBluetooth(useToken) }
            permLauncher.launch(needed.toTypedArray())
        }
    }

    @SuppressLint("MissingPermission")
    private fun connectBluetooth(useToken: Boolean) {
        val tok = btToken.trim()
        if (useToken && tok.isEmpty()) {
            statusMessage = "Scan a valid ClapSlide QR code first."
            return
        }
        val mac = btMac.trim().uppercase()
        if (!BluetoothAdapter.checkBluetoothAddress(mac)) {
            statusMessage = "Invalid Bluetooth MAC address: $mac"
            return
        }
        val adapter = (getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
        if (adapter == null || !adapter.isEnabled) {
            statusMessage = "Turn ON Bluetooth on your phone first."
            return
        }

        statusMessage = "Connecting to $mac (Ch $btChannel)…"
        btWriteExec.execute {
            try {
                try { adapter.cancelDiscovery() } catch (_: Exception) {}
                val device: BluetoothDevice = adapter.getRemoteDevice(mac)
                val sock = connectRfcommWithFallback(device, btChannel)

                val out = sock.outputStream
                val reader = BufferedReader(InputStreamReader(sock.inputStream))
                val authLine = if (useToken) "AUTH_TOKEN $tok\n" else "CONNECT\n"
                out.write(authLine.toByteArray(Charsets.UTF_8))
                out.flush()

                val resp = reader.readLine()?.trim().orEmpty()
                if (!resp.startsWith("OK")) {
                    sock.close()
                    val friendly = when {
                        resp.contains("INVALID_QR") -> "QR expired. Click Disconnect / New QR on PC and scan again."
                        else -> "Connection failed: $resp"
                    }
                    runOnUiThread { statusMessage = friendly }
                    return@execute
                }

                btSocket = sock
                btOut = out
                getSharedPreferences("clapslide_bt", Context.MODE_PRIVATE)
                    .edit()
                    .putString("bt_mac", mac)
                    .putInt("bt_ch", btChannel)
                    .apply()

                runOnUiThread {
                    connected = true
                    camGestureEnabled = false
                    lastActionLabel = "Bluetooth Connected"
                    buzz(double = true)
                }

                btReaderThread = Thread {
                    try {
                        while (connected) {
                            val line = reader.readLine() ?: break
                            if (line.startsWith("S ")) {
                                val parts = line.split(" ", limit = 4)
                                val cur = parts.getOrNull(1)?.toIntOrNull() ?: 0
                                val tot = parts.getOrNull(2)?.toIntOrNull() ?: 0
                                val dk = parts.getOrNull(3).orEmpty()
                                runOnUiThread {
                                    currentSlide = cur
                                    totalSlides = tot
                                    deckName = dk
                                }
                            }
                        }
                    } catch (_: Exception) {
                    } finally {
                        if (connected) {
                            runOnUiThread { disconnectBt("Bluetooth connection closed.") }
                        }
                    }
                }.apply { isDaemon = true; start() }
            } catch (e: Exception) {
                runOnUiThread {
                    statusMessage = "Bluetooth connect failed (${e.message ?: e.javaClass.simpleName}). Ensure ClapSlide is open on PC."
                }
            }
        }
    }

    @SuppressLint("MissingPermission")
    private fun connectRfcommWithFallback(device: BluetoothDevice, channel: Int): BluetoothSocket {
        val methods = listOf("createInsecureRfcommSocket", "createRfcommSocket")
        var lastErr: Exception? = null
        for (name in methods) {
            var sock: BluetoothSocket? = null
            try {
                val m = device.javaClass.getMethod(name, Int::class.javaPrimitiveType)
                sock = m.invoke(device, channel) as BluetoothSocket
                sock.connect()
                return sock
            } catch (e: Exception) {
                lastErr = e
                try { sock?.close() } catch (_: Exception) {}
            }
        }
        throw lastErr ?: java.io.IOException("Bluetooth RFCOMM connection failed")
    }

    private fun disconnectBt(msg: String) {
        connected = false
        camGestureEnabled = false
        try { btOut?.close() } catch (_: Exception) {}
        try { btSocket?.close() } catch (_: Exception) {}
        btOut = null
        btSocket = null
        if (msg.isNotEmpty()) statusMessage = msg
    }

    private fun sendCommand(action: String, source: String) {
        val out = btOut ?: return
        buzz(double = action == "first")
        lastActionLabel = "$source → ${action.uppercase()}"
        btWriteExec.execute {
            try {
                out.write("C $action\n".toByteArray(Charsets.UTF_8))
                out.flush()
            } catch (_: Exception) {
                runOnUiThread { disconnectBt("Bluetooth disconnected.") }
            }
        }
    }

    private fun sendLaser(nx: Float, ny: Float, active: Boolean) {
        if (!connected || btOut == null) return
        val now = System.currentTimeMillis()
        if (active && now - lastLaserSentMs < 14L) {
            pendingLaser.set(Triple(nx, ny, true))
            return
        }
        lastLaserSentMs = now
        pendingLaser.set(Triple(nx, ny, active))
        if (laserBusy.compareAndSet(false, true)) {
            btWriteExec.execute {
                try {
                    val out = btOut
                    if (out != null) {
                        while (true) {
                            val pt = pendingLaser.getAndSet(null) ?: break
                            val a = if (pt.third) 1 else 0
                            val msg = "P %.3f %.3f %d\n".format(pt.first, pt.second, a)
                            out.write(msg.toByteArray(Charsets.UTF_8))
                        }
                        out.flush()
                    }
                } catch (_: Exception) {
                } finally {
                    laserBusy.set(false)
                    val rem = pendingLaser.get()
                    if (rem != null) sendLaser(rem.first, rem.second, rem.third)
                }
            }
        }
    }

    private fun toggleDark() {
        darkMode = !darkMode
        savePref("dark_mode", darkMode)
    }

    private fun savePref(key: String, value: Boolean) {
        getSharedPreferences("clapslide_bt", Context.MODE_PRIVATE).edit().putBoolean(key, value).apply()
    }

    private fun buzz(double: Boolean = false) {
        if (!vibrateEnabled) return
        try {
            val vibrator = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                (getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager).defaultVibrator
            } else {
                @Suppress("DEPRECATION")
                getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                if (double) {
                    vibrator.vibrate(VibrationEffect.createWaveform(longArrayOf(0, 40, 40, 40), -1))
                } else {
                    vibrator.vibrate(VibrationEffect.createOneShot(20, VibrationEffect.DEFAULT_AMPLITUDE))
                }
            } else {
                @Suppress("DEPRECATION")
                vibrator.vibrate(25)
            }
        } catch (_: Exception) {}
    }
}

@Composable
private fun ConnectBluetoothScreen(
    pal: Palette,
    devices: List<BtDeviceItem>,
    scanning: Boolean,
    status: String,
    darkMode: Boolean,
    onScanQr: () -> Unit,
    onScanDevices: () -> Unit,
    onSelectDevice: (BtDeviceItem) -> Unit,
    onToggleDark: () -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .safeDrawingPadding()
            .verticalScroll(rememberScrollState())
            .padding(24.dp),
        verticalArrangement = Arrangement.Center,
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "ClapSlide",
                fontSize = 28.sp,
                fontWeight = FontWeight.Black,
                color = pal.ink,
                letterSpacing = (-0.8).sp,
            )
            ChipToggle(pal, if (darkMode) "LIGHT" else "DARK", darkMode, onToggleDark)
        }
        Spacer(Modifier.height(4.dp))
        Text(
            text = "Direct Bluetooth Remote • Scan QR or Tap a Device",
            fontSize = 12.sp,
            color = pal.muted,
        )
        Spacer(Modifier.height(20.dp))

        Box(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(14.dp))
                .background(pal.card)
                .border(1.dp, pal.border, RoundedCornerShape(14.dp))
                .padding(18.dp),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(
                    text = "SCAN QR DIRECT CONNECTION",
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    letterSpacing = 1.2.sp,
                    color = Sage,
                )
                Button(
                    onClick = onScanQr,
                    modifier = Modifier.fillMaxWidth().height(52.dp),
                    shape = RoundedCornerShape(10.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = Vermilion),
                ) {
                    Text(
                        text = "Scan QR Code",
                        fontSize = 15.sp,
                        fontWeight = FontWeight.Black,
                        color = Color(0xFFFFFDFA),
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "AVAILABLE CLAPSLIDE PCS",
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 1.0.sp,
                        color = pal.muted,
                    )
                    ChipToggle(
                        pal = pal,
                        label = if (scanning) "SCANNING…" else "SCAN",
                        on = scanning,
                        onClick = onScanDevices,
                    )
                }

                if (devices.isEmpty()) {
                    OutlinedButton(
                        onClick = onScanDevices,
                        modifier = Modifier.fillMaxWidth().height(48.dp),
                        shape = RoundedCornerShape(10.dp),
                        border = BorderStroke(1.dp, pal.border),
                        colors = ButtonDefaults.outlinedButtonColors(containerColor = pal.stone),
                    ) {
                        Text(
                            text = if (scanning) "Searching for ClapSlide PC…" else "Find ClapSlide PC",
                            fontWeight = FontWeight.Bold,
                            color = pal.ink,
                        )
                    }
                } else {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        devices.forEach { dev ->
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(10.dp))
                                    .background(pal.stone)
                                    .border(1.dp, pal.border, RoundedCornerShape(10.dp))
                                    .clickable { onSelectDevice(dev) }
                                    .padding(horizontal = 14.dp, vertical = 12.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = dev.name,
                                        fontSize = 14.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = pal.ink,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                    )
                                    Text(
                                        text = if (dev.bonded) "Saved • ${dev.mac}" else "Nearby • ${dev.mac}",
                                        fontSize = 11.sp,
                                        color = pal.muted,
                                    )
                                }
                                Text(
                                    text = "Connect →",
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.ExtraBold,
                                    color = Vermilion,
                                )
                            }
                        }
                    }
                }

                Text(
                    text = status,
                    fontSize = 12.sp,
                    color = pal.muted,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}

@Composable
private fun RemoteScreen(
    pal: Palette,
    currentSlide: Int,
    totalSlides: Int,
    deckName: String,
    lastAction: String,
    darkMode: Boolean,
    vibrateOn: Boolean,
    shakeOn: Boolean,
    volumeOn: Boolean,
    camOn: Boolean,
    onToggleDark: () -> Unit,
    onToggleVib: () -> Unit,
    onToggleShake: () -> Unit,
    onToggleVol: () -> Unit,
    onToggleCam: () -> Unit,
    onCommand: (String, String) -> Unit,
    onCyclePointer: () -> Unit,
    pointerStyle: String,
    onLaser: (Float, Float, Boolean) -> Unit,
    onDisconnect: () -> Unit,
) {
    var dotX by remember { mutableFloatStateOf(-1f) }
    var dotY by remember { mutableFloatStateOf(-1f) }
    var nextPressed by remember { mutableStateOf(false) }
    val nextScale by animateFloatAsState(
        targetValue = if (nextPressed) 0.96f else 1f,
        animationSpec = spring(dampingRatio = Spring.DampingRatioMediumBouncy, stiffness = Spring.StiffnessMedium),
        label = "nextScale",
    )
    val inf = rememberInfiniteTransition(label = "beacon")
    val beaconPulse by inf.animateFloat(
        initialValue = 0.45f,
        targetValue = 1.0f,
        animationSpec = infiniteRepeatable(tween(1100), RepeatMode.Reverse),
        label = "beaconPulse",
    )
    var camStatus by remember { mutableStateOf("PALM: NEXT • FIST: FIRST • 👍: BACK") }
    var camHeightDp by remember { mutableFloatStateOf(152f) }
    var pointerHeightDp by remember { mutableFloatStateOf(205f) }
    val density = LocalDensity.current.density

    Column(
        modifier = Modifier
            .fillMaxSize()
            .safeDrawingPadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(text = "ClapSlide BT", fontSize = 19.sp, fontWeight = FontWeight.Black, color = pal.ink)
            Row(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                ChipToggle(pal, "CAM", camOn, onToggleCam)
                ChipToggle(pal, "VOL", volumeOn, onToggleVol)
                ChipToggle(pal, "SHK", shakeOn, onToggleShake)
                ChipToggle(pal, "VIB", vibrateOn, onToggleVib)
                ChipToggle(pal, if (darkMode) "☀" else "☾", darkMode, onToggleDark)
            }
        }

        // Slide Counter Card
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(pal.card)
                .border(1.dp, pal.border, RoundedCornerShape(12.dp))
                .padding(14.dp),
        ) {
            Column(modifier = Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Box(
                        modifier = Modifier
                            .size(9.dp)
                            .scale(0.85f + beaconPulse * 0.35f)
                            .clip(CircleShape)
                            .background(Sage.copy(alpha = beaconPulse))
                    )
                    Text(
                        text = "BLUETOOTH CONNECTED • VOL↑/↓ • SHAKE • GESTURE",
                        fontSize = 9.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 0.7.sp,
                        color = pal.muted,
                    )
                }
                AnimatedContent(
                    targetState = if (totalSlides > 0) "$currentSlide / $totalSlides" else "-- / --",
                    transitionSpec = {
                        (fadeIn(tween(220)) + slideInVertically(tween(220)) { it / 3 }) togetherWith
                            fadeOut(tween(150))
                    },
                    label = "slideCounter",
                ) { slideTxt ->
                    Text(
                        text = slideTxt,
                        fontSize = 38.sp,
                        fontWeight = FontWeight.Black,
                        color = pal.ink,
                        letterSpacing = (-1.0).sp,
                    )
                }
                Text(
                    text = deckName.ifBlank { lastAction },
                    fontSize = 12.sp,
                    color = pal.muted,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }

        // Adjustable Native Camera Hand Gesture Box
        if (camOn) {
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                CameraGestureStrip(
                    pal = pal,
                    heightDp = camHeightDp,
                    statusText = camStatus,
                    onGesture = { act ->
                        val lbl = when (act) {
                            "next" -> "PALM → NEXT"
                            "first" -> "CLOSED PALM → FIRST"
                            "previous" -> "THUMBS UP → BACK"
                            else -> act.uppercase()
                        }
                        camStatus = lbl
                        onCommand(act, "Gesture")
                    },
                )
                Box(
                    modifier = Modifier
                        .fillMaxWidth(0.36f)
                        .height(14.dp)
                        .clip(RoundedCornerShape(99.dp))
                        .background(pal.stone)
                        .border(1.dp, pal.border, RoundedCornerShape(99.dp))
                        .pointerInput(Unit) {
                            detectVerticalDragGestures { _, dy ->
                                camHeightDp = (camHeightDp + dy / density).coerceIn(96f, 280f)
                            }
                        },
                    contentAlignment = Alignment.Center,
                ) {
                    Box(modifier = Modifier.size(width = 28.dp, height = 3.dp).clip(RoundedCornerShape(2.dp)).background(pal.muted))
                }
            }
        }

        // Adjustable 60fps Bluetooth Pointer Touchpad
        Column(
            modifier = Modifier.fillMaxWidth(),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(pointerHeightDp.dp)
                    .clip(RoundedCornerShape(14.dp))
                    .background(pal.stone)
                    .border(1.5.dp, pal.border, RoundedCornerShape(14.dp))
                .pointerInput(Unit) {
                    detectDragGestures(
                        onDragStart = { pos ->
                            dotX = (pos.x / size.width).coerceIn(0f, 1f)
                            dotY = (pos.y / size.height).coerceIn(0f, 1f)
                            onLaser(dotX, dotY, true)
                        },
                        onDrag = { change, _ ->
                            dotX = (change.position.x / size.width).coerceIn(0f, 1f)
                            dotY = (change.position.y / size.height).coerceIn(0f, 1f)
                            onLaser(dotX, dotY, true)
                        },
                        onDragEnd = { dotX = -1f; dotY = -1f; onLaser(0.5f, 0.5f, false) },
                        onDragCancel = { dotX = -1f; dotY = -1f; onLaser(0.5f, 0.5f, false) },
                    )
                }
                .pointerInput(Unit) {
                    detectTapGestures(onPress = { pos ->
                        dotX = (pos.x / size.width).coerceIn(0f, 1f)
                        dotY = (pos.y / size.height).coerceIn(0f, 1f)
                        onLaser(dotX, dotY, true)
                        tryAwaitRelease()
                        dotX = -1f; dotY = -1f
                        onLaser(0.5f, 0.5f, false)
                    })
                },
            contentAlignment = Alignment.Center,
        ) {
            Text(
                text = "POINTER: $pointerStyle  (TAP TO SWITCH)",
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.0.sp,
                color = pal.muted,
            )
            Box(
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .padding(8.dp)
                    .clip(RoundedCornerShape(6.dp))
                    .background(pal.card)
                    .border(1.dp, Vermilion, RoundedCornerShape(6.dp))
                    .clickable { onCyclePointer() }
                    .padding(horizontal = 8.dp, vertical = 4.dp),
            ) {
                Text(text = pointerStyle.uppercase(), fontSize = 9.sp, fontWeight = FontWeight.ExtraBold, color = Vermilion)
            }
            if (dotX >= 0f && dotY >= 0f) {
                Canvas(modifier = Modifier.fillMaxSize()) {
                    val cx = dotX * size.width
                    val cy = dotY * size.height
                    drawCircle(color = Vermilion.copy(alpha = 0.16f * beaconPulse), radius = 56f * (0.85f + 0.25f * beaconPulse), center = Offset(cx, cy))
                    drawCircle(color = Vermilion.copy(alpha = 0.35f), radius = 34f, center = Offset(cx, cy))
                    drawCircle(color = Vermilion, radius = 14f, center = Offset(cx, cy))
                }
            }
            }
            Box(
                modifier = Modifier
                    .fillMaxWidth(0.36f)
                    .height(14.dp)
                    .clip(RoundedCornerShape(99.dp))
                    .background(pal.stone)
                    .border(1.dp, pal.border, RoundedCornerShape(99.dp))
                    .pointerInput(Unit) {
                        detectVerticalDragGestures { _, dy ->
                            pointerHeightDp = (pointerHeightDp + dy / density).coerceIn(110f, 360f)
                        }
                    },
                contentAlignment = Alignment.Center,
            ) {
                Box(modifier = Modifier.size(width = 28.dp, height = 3.dp).clip(RoundedCornerShape(2.dp)).background(pal.muted))
            }
        }

        Button(
            onClick = {
                nextPressed = true
                onCommand("next", "Tap")
                nextPressed = false
            },
            modifier = Modifier.fillMaxWidth().height(72.dp).scale(nextScale),
            shape = RoundedCornerShape(14.dp),
            colors = ButtonDefaults.buttonColors(containerColor = Vermilion),
            border = BorderStroke(1.dp, VermilionDark),
        ) {
            Text(text = "NEXT", fontSize = 24.sp, fontWeight = FontWeight.Black, letterSpacing = 1.sp, color = Color(0xFFFFFDFA))
        }

        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(
                onClick = { onCommand("previous", "Tap") },
                modifier = Modifier.weight(1f).height(52.dp),
                shape = RoundedCornerShape(10.dp),
                border = BorderStroke(1.dp, pal.border),
                colors = ButtonDefaults.outlinedButtonColors(containerColor = pal.card),
            ) { Text("← Back", fontWeight = FontWeight.Bold, color = pal.ink) }
            OutlinedButton(
                onClick = { onCommand("first", "Tap") },
                modifier = Modifier.weight(1f).height(52.dp),
                shape = RoundedCornerShape(10.dp),
                border = BorderStroke(1.dp, pal.border),
                colors = ButtonDefaults.outlinedButtonColors(containerColor = pal.card),
            ) { Text("First Slide", fontWeight = FontWeight.Bold, color = pal.ink) }
        }

        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(
                onClick = { onCommand("blackout", "Tap") },
                modifier = Modifier.weight(2f).height(46.dp),
                shape = RoundedCornerShape(10.dp),
                border = BorderStroke(1.dp, pal.border),
                colors = ButtonDefaults.outlinedButtonColors(containerColor = pal.card),
            ) { Text("Black Screen", fontWeight = FontWeight.Bold, color = pal.ink) }
            OutlinedButton(
                onClick = onDisconnect,
                modifier = Modifier.weight(1f).height(46.dp),
                shape = RoundedCornerShape(10.dp),
                border = BorderStroke(1.dp, pal.border),
                colors = ButtonDefaults.outlinedButtonColors(containerColor = pal.stone),
            ) { Text("Disconnect", fontWeight = FontWeight.Bold, color = pal.muted) }
        }
    }
}

@Composable
private fun CameraGestureStrip(
    pal: Palette,
    heightDp: Float,
    statusText: String,
    onGesture: (String) -> Unit,
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val exec = remember { Executors.newSingleThreadExecutor() }
    val previewView = remember {
        PreviewView(context).apply {
            implementationMode = PreviewView.ImplementationMode.COMPATIBLE
            scaleType = PreviewView.ScaleType.FILL_CENTER
        }
    }

    DisposableEffect(Unit) {
        val future = ProcessCameraProvider.getInstance(context)
        var lastGesture = ""
        var streak = 0
        var lastTrigger = 0L

        val listener = Runnable {
            try {
                val provider = future.get()
                val preview = Preview.Builder().build().also {
                    it.setSurfaceProvider(previewView.surfaceProvider)
                }
                val analysis = ImageAnalysis.Builder()
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                    .build()
                    .also { ia ->
                        ia.setAnalyzer(exec) { img: ImageProxy ->
                            try {
                                val w = img.width
                                val h = img.height
                                val yPlane = img.planes[0]
                                val uPlane = img.planes[1]
                                val vPlane = img.planes[2]
                                val yBuf = yPlane.buffer
                                val uBuf = uPlane.buffer
                                val vBuf = vPlane.buffer

                                val gw = 40
                                val gh = 30
                                val skin = BooleanArray(gw * gh)
                                var minX = gw
                                var maxX = -1
                                var minY = gh
                                var maxY = -1
                                var area = 0

                                for (gy in 0 until gh) {
                                    val py = (gy * h) / gh
                                    val yRow = py * yPlane.rowStride
                                    val uvRow = (py / 2) * uPlane.rowStride
                                    val vRow = (py / 2) * vPlane.rowStride
                                    for (gx in 0 until gw) {
                                        val px = (gx * w) / gw
                                        val yIdx = yRow + px * yPlane.pixelStride
                                        val uIdx = uvRow + (px / 2) * uPlane.pixelStride
                                        val vIdx = vRow + (px / 2) * vPlane.pixelStride
                                        if (yIdx < yBuf.limit() && uIdx < uBuf.limit() && vIdx < vBuf.limit()) {
                                            val yVal = yBuf.get(yIdx).toInt() and 0xFF
                                            val cb = uBuf.get(uIdx).toInt() and 0xFF
                                            val cr = vBuf.get(vIdx).toInt() and 0xFF
                                            if (yVal > 45 && cb in 77..127 && cr in 133..178) {
                                                skin[gy * gw + gx] = true
                                                area++
                                                if (gx < minX) minX = gx
                                                if (gx > maxX) maxX = gx
                                                if (gy < minY) minY = gy
                                                if (gy > maxY) maxY = gy
                                            }
                                        }
                                    }
                                }

                                var detected = ""
                                if (area >= 48 && maxX > minX && maxY > minY) {
                                    val bw = (maxX - minX + 1).toFloat()
                                    val bh = (maxY - minY + 1).toFloat()
                                    val fill = area / (bw * bh)
                                    val aspect = bh / bw

                                    val yTopEnd = minY + (bh * 0.34f).toInt().coerceAtLeast(1)
                                    val yMidEnd = minY + (bh * 0.68f).toInt().coerceAtLeast(2)
                                    var topSum = 0
                                    var topRows = 0
                                    var midSum = 0
                                    var midRows = 0
                                    var maxPeaks = 0

                                    for (gy in minY..maxY) {
                                        var rowCount = 0
                                        var peaks = 0
                                        var inRun = false
                                        for (gx in minX..maxX) {
                                            val on = skin[gy * gw + gx]
                                            if (on) {
                                                rowCount++
                                                if (!inRun) {
                                                    inRun = true
                                                    peaks++
                                                }
                                            } else {
                                                inRun = false
                                            }
                                        }
                                        if (gy < yTopEnd) {
                                            topSum += rowCount
                                            topRows++
                                            if (peaks > maxPeaks) maxPeaks = peaks
                                        } else if (gy < yMidEnd) {
                                            midSum += rowCount
                                            midRows++
                                        }
                                    }

                                    val topW = if (topRows > 0) topSum.toFloat() / topRows else 0f
                                    val midW = if (midRows > 0) midSum.toFloat() / midRows else 1f
                                    val topToMid = if (midW > 0.5f) topW / midW else 1f

                                    detected = when {
                                        aspect >= 1.10f && topToMid <= 0.58f && maxPeaks <= 2 -> "previous"
                                        fill >= 0.60f && aspect in 0.62f..1.35f && topToMid >= 0.58f && maxPeaks <= 1 -> "first"
                                        maxPeaks >= 2 || (topToMid >= 0.65f && fill < 0.60f) -> "next"
                                        else -> ""
                                    }
                                }

                                if (detected.isNotEmpty() && detected == lastGesture) {
                                    streak++
                                } else {
                                    lastGesture = detected
                                    streak = if (detected.isNotEmpty()) 1 else 0
                                }

                                val now = System.currentTimeMillis()
                                if (detected.isNotEmpty() && streak >= 3 && now - lastTrigger > 1300L) {
                                    lastTrigger = now
                                    streak = 0
                                    val act = detected
                                    previewView.post { onGesture(act) }
                                }
                            } catch (_: Exception) {
                            } finally {
                                img.close()
                            }
                        }
                    }
                provider.unbindAll()
                provider.bindToLifecycle(lifecycleOwner, CameraSelector.DEFAULT_FRONT_CAMERA, preview, analysis)
            } catch (_: Exception) {}
        }
        future.addListener(listener, ContextCompat.getMainExecutor(context))
        onDispose {
            try { future.get().unbindAll() } catch (_: Exception) {}
            exec.shutdownNow()
        }
    }

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(heightDp.dp)
            .clip(RoundedCornerShape(12.dp))
            .background(Color(0xFF181715))
            .border(1.5.dp, Vermilion, RoundedCornerShape(12.dp)),
    ) {
        AndroidView(factory = { previewView }, modifier = Modifier.fillMaxSize())
        Box(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(bottom = 6.dp)
                .clip(RoundedCornerShape(99.dp))
                .background(Color(0xCC181715))
                .padding(horizontal = 10.dp, vertical = 3.dp),
        ) {
            Text(text = statusText, color = Color(0xFFF5F1E8), fontSize = 10.sp, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun QrScannerScreen(
    pal: Palette,
    onScanned: (String) -> Unit,
    onClose: () -> Unit,
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val analysisExec = remember { Executors.newSingleThreadExecutor() }
    val previewView = remember {
        PreviewView(context).apply {
            implementationMode = PreviewView.ImplementationMode.COMPATIBLE
            scaleType = PreviewView.ScaleType.FILL_CENTER
        }
    }
    var handled by remember { mutableStateOf(false) }

    val reader = remember {
        MultiFormatReader().apply {
            setHints(mapOf(DecodeHintType.POSSIBLE_FORMATS to listOf(BarcodeFormat.QR_CODE)))
        }
    }

    DisposableEffect(Unit) {
        val future = ProcessCameraProvider.getInstance(context)
        val listener = Runnable {
            try {
                val provider = future.get()
                val preview = Preview.Builder().build().also { it.setSurfaceProvider(previewView.surfaceProvider) }
                val analysis = ImageAnalysis.Builder()
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                    .build()
                    .also { imgAnalysis ->
                        imgAnalysis.setAnalyzer(analysisExec) { image: ImageProxy ->
                            try {
                                if (!handled) {
                                    val buf = image.planes[0].buffer
                                    val bytes = ByteArray(buf.remaining())
                                    buf.get(bytes)
                                    val source = PlanarYUVLuminanceSource(
                                        bytes, image.width, image.height, 0, 0, image.width, image.height, false,
                                    )
                                    val res = reader.decodeWithState(BinaryBitmap(HybridBinarizer(source)))
                                    val text = res.text?.trim().orEmpty()
                                    if (text.startsWith("clapslide://bt")) {
                                        handled = true
                                        previewView.post { onScanned(text) }
                                    }
                                }
                            } catch (_: Exception) {
                            } finally {
                                reader.reset()
                                image.close()
                            }
                        }
                    }
                provider.unbindAll()
                provider.bindToLifecycle(lifecycleOwner, CameraSelector.DEFAULT_BACK_CAMERA, preview, analysis)
            } catch (_: Exception) {}
        }
        future.addListener(listener, ContextCompat.getMainExecutor(context))
        onDispose {
            try { future.get().unbindAll() } catch (_: Exception) {}
            analysisExec.shutdownNow()
        }
    }

    Box(modifier = Modifier.fillMaxSize().background(Color(0xFF0E0E0C))) {
        AndroidView(factory = { previewView }, modifier = Modifier.fillMaxSize())
        Canvas(modifier = Modifier.fillMaxSize()) {
            val boxSize = size.minDimension * 0.64f
            val left = (size.width - boxSize) / 2f
            val top = (size.height - boxSize) / 2f
            drawRoundRect(
                color = Vermilion,
                topLeft = Offset(left, top),
                size = Size(boxSize, boxSize),
                cornerRadius = CornerRadius(24f, 24f),
                style = Stroke(width = 6f),
            )
        }
        Column(
            modifier = Modifier.fillMaxSize().safeDrawingPadding().padding(24.dp),
            verticalArrangement = Arrangement.SpaceBetween,
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).background(Color(0xCC181715)).padding(horizontal = 14.dp, vertical = 8.dp),
            ) {
                Text("Scan the ClapSlide Bluetooth QR code", color = Color(0xFFF5F1E8), fontSize = 13.sp, fontWeight = FontWeight.Bold)
            }
            Button(
                onClick = onClose,
                shape = RoundedCornerShape(10.dp),
                colors = ButtonDefaults.buttonColors(containerColor = pal.card),
            ) { Text("Cancel", color = pal.ink, fontWeight = FontWeight.Bold) }
        }
    }
}

@Composable
private fun ChipToggle(pal: Palette, label: String, on: Boolean, onClick: () -> Unit) {
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .background(pal.card)
            .border(1.dp, if (on) Vermilion else pal.border, RoundedCornerShape(6.dp))
            .clickable { onClick() }
            .padding(horizontal = 7.dp, vertical = 5.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(text = label, fontSize = 10.sp, fontWeight = FontWeight.ExtraBold, color = if (on) Vermilion else pal.muted)
    }
}
