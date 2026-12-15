package com.freemind.courseraoffline.data.auth

import com.freemind.courseraoffline.data.api.DeviceChallengeIn
import com.freemind.courseraoffline.data.api.DeviceChallengeOut
import com.freemind.courseraoffline.data.api.DevicePairIn
import com.freemind.courseraoffline.data.api.DevicePairOut
import com.freemind.courseraoffline.data.api.DeviceVerifyIn
import com.freemind.courseraoffline.data.api.DeviceVerifyOut
import com.freemind.courseraoffline.data.prefs.DeviceKeyStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import java.util.concurrent.TimeUnit

/**
 * SSH-like device authentication against the NAS.
 *
 * Pairing (LAN only): the server generates an ECDSA P-256 key pair and transfers the
 * private key to this device exactly once. Anywhere afterwards, this client proves its
 * identity by signing a server nonce — no username/password involved.
 */
class DeviceAuthClient(
    private val keyStore: DeviceKeyStore,
    private val serverUrlProvider: suspend () -> String,
) {
    private val json = Json { ignoreUnknownKeys = true }
    private val http = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    /** Pair while on the same network as the server. Returns the device id. */
    suspend fun pair(name: String): Int = withContext(Dispatchers.IO) {
        val url = serverUrlProvider().trimEnd('/') + "/api/device/pair"
        val body = json.encodeToString(DevicePairIn.serializer(), DevicePairIn(name))
            .toRequestBody("application/json".toMediaType())
        val request = Request.Builder().url(url).post(body).build()
        http.newCall(request).execute().use { response ->
            val payload = response.body?.string().orEmpty()
            if (!response.isSuccessful) {
                throw DeviceAuthException("pairing failed: HTTP ${response.code} $payload")
            }
            val paired = json.decodeFromString(DevicePairOut.serializer(), payload)
            keyStore.storePairing(paired.deviceId, paired.name, paired.privateKeyPem)
            paired.deviceId
        }
    }

    /** Runs one challenge → sign → verify round and caches the session token. */
    suspend fun authenticate(): String? = withContext(Dispatchers.IO) {
        val credentials = keyStore.credentials() ?: return@withContext null
        val base = serverUrlProvider().trimEnd('/')
        val challengeBody = json.encodeToString(
            DeviceChallengeIn.serializer(),
            DeviceChallengeIn(credentials.deviceId),
        ).toRequestBody("application/json".toMediaType())
        val challengeRequest = Request.Builder()
            .url("$base/api/device/challenge")
            .post(challengeBody)
            .build()
        val nonce = http.newCall(challengeRequest).execute().use { response ->
            val payload = response.body?.string().orEmpty()
            if (!response.isSuccessful) {
                throw DeviceAuthException("challenge failed: HTTP ${response.code} $payload")
            }
            json.decodeFromString(DeviceChallengeOut.serializer(), payload).nonce
        }
        val signature = DeviceAuthSigner.sign(credentials.privateKeyPem, nonce)
        val verifyBody = json.encodeToString(
            DeviceVerifyIn.serializer(),
            DeviceVerifyIn(credentials.deviceId, nonce, signature),
        ).toRequestBody("application/json".toMediaType())
        val verifyRequest = Request.Builder()
            .url("$base/api/device/verify")
            .post(verifyBody)
            .build()
        http.newCall(verifyRequest).execute().use { response ->
            val payload = response.body?.string().orEmpty()
            if (!response.isSuccessful) {
                throw DeviceAuthException("verify failed: HTTP ${response.code} $payload")
            }
            val verified = json.decodeFromString(DeviceVerifyOut.serializer(), payload)
            val expiresAt = runCatching {
                java.time.Instant.parse(verified.expiresAt).toEpochMilli()
            }.getOrDefault(0L)
            keyStore.storeSession(verified.token, expiresAt)
            verified.token
        }
    }

    suspend fun unpair() {
        keyStore.clear()
    }

    /** Fresh cached token, or `null` when there is nothing usable (never blocks on network). */
    suspend fun cachedToken(): String? =
        if (keyStore.isTokenFresh()) keyStore.session()?.token else null

    suspend fun canAuthenticate(): Boolean = keyStore.hasPrivateKey()
}

class DeviceAuthException(message: String) : RuntimeException(message)

/**
 * OkHttp interceptor: attaches the device session header and transparently
 * re-authenticates once when the server rejects the request with 401.
 */
class DeviceAuthInterceptor(private val auth: DeviceAuthClient) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val token = runBlocking { auth.cachedToken() }
        val authorized = if (token != null) {
            request.newBuilder().header(AUTH_HEADER, "Device $token").build()
        } else {
            request
        }
        val response = chain.proceed(authorized)
        if (response.code == 401 && runBlocking { auth.canAuthenticate() }) {
            val fresh = runBlocking {
                runCatching { auth.authenticate() }.getOrNull()
            }
            if (fresh != null) {
                response.close()
                val retry = request.newBuilder().header(AUTH_HEADER, "Device $fresh").build()
                return chain.proceed(retry)
            }
        }
        return response
    }

    companion object {
        const val AUTH_HEADER = "Authorization"
    }
}
