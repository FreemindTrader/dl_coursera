package com.freemind.courseraoffline

import android.app.Application
import androidx.work.Configuration
import androidx.work.ListenableWorker
import androidx.work.WorkerParameters
import com.freemind.courseraoffline.data.api.CourseraApi
import com.freemind.courseraoffline.data.auth.DeviceAuthClient
import com.freemind.courseraoffline.data.auth.DeviceAuthInterceptor
import com.freemind.courseraoffline.data.db.AppDatabase
import com.freemind.courseraoffline.data.prefs.DeviceKeyStore
import com.freemind.courseraoffline.data.prefs.SettingsStore
import com.freemind.courseraoffline.data.repo.FileLayout
import com.freemind.courseraoffline.data.repo.LibraryRepository
import com.freemind.courseraoffline.download.DownloadQueue
import com.freemind.courseraoffline.download.SyncNotifications
import com.freemind.courseraoffline.download.SyncWorker
import com.freemind.courseraoffline.progress.ProgressSyncer
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import java.util.concurrent.TimeUnit

/** Manual dependency container — no DI framework to keep the build simple. */
class AppContainer(private val app: Application) {
    val settings = SettingsStore(app)
    val db: AppDatabase = AppDatabase.build(app)
    val files = FileLayout(app)
    val downloadQueue = DownloadQueue(db, files, settings)
    val deviceKeys = DeviceKeyStore(app)

    val deviceAuth = DeviceAuthClient(deviceKeys) { settings.current().serverUrl }

    /** HTTP client used for every NAS call; attaches/renews the device session token. */
    val authedClient: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .addInterceptor(DeviceAuthInterceptor(deviceAuth))
            .build()
    }

    /** Download client with the same device auth (used by SyncWorker/FileDownloader). */
    val downloadClient: OkHttpClient by lazy {
        DownloadQueue.defaultClient().newBuilder()
            .addInterceptor(DeviceAuthInterceptor(deviceAuth))
            .build()
    }

    private val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
        coerceInputValues = true
    }

    @Volatile
    private var cachedApi: Pair<String, CourseraApi>? = null

    /** Rebuilds Retrofit when the server URL changes (never caches credentials). */
    suspend fun api(): CourseraApi {
        val url = settings.current().serverUrl
        cachedApi?.let { (cached, api) -> if (cached == url) return api }
        val api = Retrofit.Builder()
            .baseUrl(ensureTrailingSlash(url))
            .client(authedClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(CourseraApi::class.java)
        cachedApi = url to api
        return api
    }

    suspend fun repository(): LibraryRepository = LibraryRepository(api(), db.courseDao(), db.syncStateDao(), files)

    suspend fun progressSyncer(): ProgressSyncer = ProgressSyncer(api(), db)

    /** Kick a content sync run honoring the Wi-Fi-only preference. */
    suspend fun startSync() {
        val requireWifi = settings.current().wifiOnly
        SyncWorker.enqueue(app, requireWifi)
    }

    private fun ensureTrailingSlash(url: String): String =
        if (url.endsWith('/')) url else "$url/"
}

class CourseraOfflineApp : Application(), Configuration.Provider {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
        SyncNotifications.ensureChannel(this)
    }

    override val workManagerConfiguration: Configuration
        get() = Configuration.Builder()
            .setMinimumLoggingLevel(android.util.Log.INFO)
            // SyncWorker needs container deps (db/files/settings); WorkManager's default
            // reflection factory only knows (Context, WorkerParameters) constructors, so
            // without this factory the worker fails to instantiate on-device and queued
            // downloads stay "pending" forever.
            .setWorkerFactory(object : androidx.work.WorkerFactory() {
                override fun createWorker(
                    appContext: android.content.Context,
                    workerClassName: String,
                    workerParameters: WorkerParameters,
                ): ListenableWorker? = when (workerClassName) {
                    SyncWorker::class.java.name -> SyncWorker(
                        appContext,
                        workerParameters,
                        container.db,
                        container.files,
                        container.settings,
                        container.downloadClient,
                    )
                    else -> null
                }
            })
            .build()
}
