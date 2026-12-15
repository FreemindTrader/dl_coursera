package com.freemind.courseraoffline.ui.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.freemind.courseraoffline.AppContainer
import com.freemind.courseraoffline.data.repo.parseTimestamp
import com.freemind.courseraoffline.ui.ErrorBanner
import kotlinx.coroutines.launch
import java.net.URI

@Composable
fun SettingsScreen(container: AppContainer) {
    val scope = rememberCoroutineScope()
    val settings by container.settings.settings.collectAsState(
        initial = com.freemind.courseraoffline.data.prefs.AppSettings(
            serverUrl = "http://10.86.12.88:8484", wifiOnly = true, concurrency = 2,
            autoSyncProgress = true, videoOnlyDefault = true,
        )
    )
    var serverUrl by remember(settings.serverUrl) { mutableStateOf(settings.serverUrl) }
    var result by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }
    var deviceStatus by remember { mutableStateOf("…") }
    androidx.compose.runtime.LaunchedEffect(Unit) {
        val credentials = container.deviceKeys.credentials()
        deviceStatus = if (credentials != null) {
            "Paired as \"${credentials.deviceName}\" (device ${credentials.deviceId})"
        } else {
            "Not paired"
        }
    }

    Column(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text("Settings", style = MaterialTheme.typography.headlineMedium)

        OutlinedTextField(
            value = serverUrl,
            onValueChange = { serverUrl = it },
            label = { Text("Server URL (NAS)") },
            modifier = Modifier.fillMaxWidth(),
            supportingText = {
                Text(
                    "LAN: http://10.86.12.88:8484 · HTTPS recommended for any non-LAN host. " +
                        "Cleartext HTTP is allowed only for the trusted hosts in the app's network security config.",
                    style = MaterialTheme.typography.bodySmall,
                )
            },
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = {
                scope.launch {
                    error = ""; result = ""
                    val url = serverUrl.trim().trimEnd('/')
                    if (!isValidServerUrl(url)) {
                        error = "Enter a valid http(s) URL, e.g. http://10.86.12.88:8484"
                        return@launch
                    }
                    container.settings.setServerUrl(url)
                    try {
                        val health = container.api().health()
                        result = "Connected: ${health.courses} courses, ${health.lessons} lessons (v${health.version})"
                    } catch (e: Exception) {
                        error = "Connection failed: ${e.message ?: "unknown error"}"
                    }
                }
            }) { Text("Test Connection") }
            Button(onClick = {
                scope.launch {
                    try {
                        val synced = container.progressSyncer().syncPending()
                        result = "Progress synced: $synced change(s)"
                    } catch (e: Exception) {
                        error = "Progress sync failed: ${e.message ?: "offline?"}"
                    }
                }
            }) { Text("Sync Progress Now") }
        }
        ErrorBanner(error)
        if (result.isNotEmpty()) {
            Text(result, color = MaterialTheme.colorScheme.secondary, style = MaterialTheme.typography.bodyMedium)
        }

        SettingSwitch(
            label = "Wi-Fi only downloads (recommended)",
            checked = settings.wifiOnly,
            onChange = { scope.launch { container.settings.setWifiOnly(it) } },
        )
        SettingSwitch(
            label = "Auto-sync learning progress on reconnect",
            checked = settings.autoSyncProgress,
            onChange = { scope.launch { container.settings.setAutoSyncProgress(it) } },
        )
        SettingSwitch(
            label = "Default to videos only when selecting lessons",
            checked = settings.videoOnlyDefault,
            onChange = { scope.launch { container.settings.setVideoOnlyDefault(it) } },
        )

        Text(
            "Download concurrency (cellular/remote): ${settings.concurrency}",
            style = MaterialTheme.typography.bodyMedium,
        )
        Text(
            "On the same Wi-Fi/LAN as the server all files download in parallel at full speed.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            for (value in 1..4) {
                Button(onClick = { scope.launch { container.settings.setConcurrency(value) } }) {
                    Text("$value${if (value == settings.concurrency) " ✓" else ""}")
                }
            }
        }

        DevicePairingSection(container, deviceStatus, onDeviceStatus = { deviceStatus = it })

        Text(
            "Downloads are stored in app-private storage and survive restarts. " +
                "Deleting content on the phone never deletes NAS content. " +
                "Coursera cookies are never stored on this device.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun SettingSwitch(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
        Text(label, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        Switch(checked = checked, onCheckedChange = onChange)
    }
}

@Composable
private fun DevicePairingSection(
    container: AppContainer,
    status: String,
    onDeviceStatus: (String) -> Unit,
) {
    val scope = rememberCoroutineScope()
    var pairingError by remember { mutableStateOf("") }

    Text("Device key pairing", style = MaterialTheme.typography.titleMedium)
    Text(
        status,
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
    if (pairingError.isNotEmpty()) {
        Text(pairingError, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
    }
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Button(onClick = {
            scope.launch {
                pairingError = ""
                try {
                    val deviceId = container.deviceAuth.pair(
                        android.os.Build.MODEL.takeIf { it.isNotBlank() } ?: "phone"
                    )
                    onDeviceStatus("Paired (device $deviceId) — private key stored on this phone")
                } catch (e: Exception) {
                    pairingError = "Pairing failed: ${e.javaClass.simpleName}: " +
                        "${e.message ?: "no detail"} " +
                        "(pairing requires the same Wi-Fi/LAN as the server)"
                }
            }
        }) { Text("Pair with server") }
        Button(onClick = {
            scope.launch {
                pairingError = ""
                container.deviceAuth.unpair()
                onDeviceStatus("Not paired")
            }
        }) { Text("Remove key") }
    }
    Text(
        "Pairing works on the same Wi-Fi/LAN only. The server transfers a private key " +
            "to this phone once; afterwards this phone signs challenges automatically — " +
            "no username or password is ever used.",
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

/** Enforce https for non-private hosts; never accept credentials in the URL. */
internal fun isValidServerUrl(url: String): Boolean {
    return try {
        val uri = URI(url)
        if (uri.scheme !in setOf("http", "https")) return false
        if (!uri.userInfo.isNullOrEmpty()) return false
        val host = uri.host ?: return false
        if (uri.scheme == "http") {
            // Cleartext only for private/loopback addresses; public hosts must use HTTPS.
            val parts = host.split('.').mapNotNull { it.toIntOrNull() }
            val isPrivateV4 = parts.size == 4 && (
                parts[0] == 10 || (parts[0] == 192 && parts[1] == 168) ||
                    (parts[0] == 172 && parts[1] in 16..31) || parts[0] == 127
                )
            val isLocalName = !host.contains('.') && host != "localhost" || host.endsWith(".local")
            isPrivateV4 || isLocalName || host == "localhost"
        } else {
            true
        }
    } catch (_: Exception) {
        false
    }
}
