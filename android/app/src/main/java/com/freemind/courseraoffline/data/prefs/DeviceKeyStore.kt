package com.freemind.courseraoffline.data.prefs

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import kotlinx.coroutines.flow.first

/**
 * Stores the paired-device credentials: the server-generated private key (transferred
 * exactly once during LAN pairing) and the current bearer session token.
 *
 * DataStore is app-private storage (`files/datastore`); the key survives reinstalls of
 * app data the same way as the downloaded library.
 */
class DeviceKeyStore(private val context: Context) {
    private object Keys {
        val DEVICE_ID = intPreferencesKey("device_id")
        val DEVICE_NAME = stringPreferencesKey("device_name")
        val PRIVATE_KEY_PEM = stringPreferencesKey("device_private_key_pem")
        val TOKEN = stringPreferencesKey("device_token")
        val TOKEN_EXPIRES_AT = longPreferencesKey("device_token_expires_at")
    }

    data class Credentials(
        val deviceId: Int,
        val deviceName: String,
        val privateKeyPem: String,
    )

    data class Session(
        val token: String,
        val expiresAtEpochMillis: Long,
    )

    suspend fun credentials(): Credentials? {
        val prefs = context.dataStore.data.first()
        val key = prefs[Keys.PRIVATE_KEY_PEM] ?: return null
        return Credentials(
            deviceId = prefs[Keys.DEVICE_ID] ?: return null,
            deviceName = prefs[Keys.DEVICE_NAME] ?: "",
            privateKeyPem = key,
        )
    }

    suspend fun session(): Session? {
        val prefs = context.dataStore.data.first()
        val token = prefs[Keys.TOKEN] ?: return null
        return Session(token, prefs[Keys.TOKEN_EXPIRES_AT] ?: 0L)
    }

    suspend fun hasPrivateKey(): Boolean = credentials() != null

    suspend fun isTokenFresh(): Boolean {
        val session = session() ?: return false
        return session.expiresAtEpochMillis > System.currentTimeMillis() + FRESH_MARGIN_MILLIS
    }

    suspend fun storePairing(deviceId: Int, deviceName: String, privateKeyPem: String) {
        context.dataStore.edit { prefs ->
            prefs[Keys.DEVICE_ID] = deviceId
            prefs[Keys.DEVICE_NAME] = deviceName
            prefs[Keys.PRIVATE_KEY_PEM] = privateKeyPem
            // A new pairing invalidates any previously stored session.
            prefs.remove(Keys.TOKEN)
            prefs.remove(Keys.TOKEN_EXPIRES_AT)
        }
    }

    suspend fun storeSession(token: String, expiresAtEpochMillis: Long) {
        context.dataStore.edit { prefs ->
            prefs[Keys.TOKEN] = token
            prefs[Keys.TOKEN_EXPIRES_AT] = expiresAtEpochMillis
        }
    }

    suspend fun clear() {
        context.dataStore.edit { prefs ->
            prefs.remove(Keys.DEVICE_ID)
            prefs.remove(Keys.DEVICE_NAME)
            prefs.remove(Keys.PRIVATE_KEY_PEM)
            prefs.remove(Keys.TOKEN)
            prefs.remove(Keys.TOKEN_EXPIRES_AT)
        }
    }

    companion object {
        /** Re-authenticate slightly before the token actually expires. */
        const val FRESH_MARGIN_MILLIS = 5L * 60 * 1000
    }
}
