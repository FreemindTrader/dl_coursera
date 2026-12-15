package com.freemind.courseraoffline.data.prefs

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

// Shared by SettingsStore and DeviceKeyStore; must stay a single instance per file.
internal val Context.dataStore by preferencesDataStore(name = "settings")

data class AppSettings(
    val serverUrl: String,
    val wifiOnly: Boolean,
    val concurrency: Int,
    val autoSyncProgress: Boolean,
    val videoOnlyDefault: Boolean,
)

class SettingsStore(private val context: Context) {
    private object Keys {
        val SERVER_URL = stringPreferencesKey("server_url")
        val WIFI_ONLY = booleanPreferencesKey("wifi_only")
        val CONCURRENCY = intPreferencesKey("concurrency")
        val AUTO_SYNC_PROGRESS = booleanPreferencesKey("auto_sync_progress")
        val VIDEO_ONLY_DEFAULT = booleanPreferencesKey("video_only_default")
    }

    val settings: Flow<AppSettings> = context.dataStore.data.map { prefs ->
        AppSettings(
            serverUrl = prefs[Keys.SERVER_URL] ?: "http://10.86.12.88:8484",
            wifiOnly = prefs[Keys.WIFI_ONLY] ?: true,
            concurrency = prefs[Keys.CONCURRENCY] ?: 2,
            autoSyncProgress = prefs[Keys.AUTO_SYNC_PROGRESS] ?: true,
            videoOnlyDefault = prefs[Keys.VIDEO_ONLY_DEFAULT] ?: true,
        )
    }

    suspend fun current(): AppSettings = settings.first()

    suspend fun setServerUrl(url: String) {
        context.dataStore.edit { it[Keys.SERVER_URL] = url.trim().trimEnd('/') }
    }

    suspend fun setWifiOnly(enabled: Boolean) =
        context.dataStore.edit { it[Keys.WIFI_ONLY] = enabled }

    suspend fun setConcurrency(value: Int) =
        context.dataStore.edit { it[Keys.CONCURRENCY] = value.coerceIn(1, 4) }

    suspend fun setAutoSyncProgress(enabled: Boolean) =
        context.dataStore.edit { it[Keys.AUTO_SYNC_PROGRESS] = enabled }

    suspend fun setVideoOnlyDefault(enabled: Boolean) =
        context.dataStore.edit { it[Keys.VIDEO_ONLY_DEFAULT] = enabled }
}
