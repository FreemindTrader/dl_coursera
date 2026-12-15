package com.freemind.courseraoffline.download

import android.app.Notification
import android.content.Context
import android.content.pm.ServiceInfo
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.ForegroundInfo
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.freemind.courseraoffline.data.db.AppDatabase
import com.freemind.courseraoffline.data.db.ResourceState
import com.freemind.courseraoffline.data.prefs.SettingsStore
import com.freemind.courseraoffline.data.repo.FileLayout
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import okhttp3.OkHttpClient
import java.io.File

/**
 * Processes the Room download queue with configurable concurrency. Runs as a
 * foreground worker with a Wi-Fi constraint applied at enqueue time.
 */
class SyncWorker(
    context: Context,
    params: WorkerParameters,
    private val db: AppDatabase,
    private val files: FileLayout,
    private val settings: SettingsStore,
    private val httpClient: OkHttpClient = DownloadQueue.defaultClient(),
) : CoroutineWorker(context, params) {

    private val dao get() = db.courseDao()

    override suspend fun doWork(): Result {
        val appSettings = settings.current()
        // Recovery: rows left RUNNING by a previous run that was cancelled or killed
        // would never be picked up again (only QUEUED is processed).
        val snapshot = dao.downloadsFlow().first()
        val stuckRunning = snapshot.filter { it.state == ResourceState.RUNNING }
        if (stuckRunning.isNotEmpty()) {
            dao.upsertResources(stuckRunning.map { it.copy(state = ResourceState.QUEUED, updatedAt = System.currentTimeMillis()) })
        }
        val queue = snapshot.filter { it.state == ResourceState.QUEUED }
        if (queue.isEmpty()) return Result.success()

        // LAN full speed: on unmetered Wi-Fi or with a private-address server, every
        // queued file transfers in parallel (10 Gb fibre + Wi-Fi 6 make a small lane
        // cap pure waste); the user concurrency setting governs remote transfers.
        val lanes = if (DownloadLanes.fullSpeed(appSettings.serverUrl, isUnmeteredNetwork())) {
            maxOf(1, queue.size)
        } else {
            appSettings.concurrency
        }
        val semaphore = Semaphore(lanes)

        setForeground(createForegroundInfo(queue.size))
        val downloader = FileDownloader(
            client = httpClient,
            baseUrl = appSettings.serverUrl,
            onProgress = { done, total -> /* per-resource updates are written in process() */ },
        )

        coroutineScope {
            queue.map { resource ->
                async {
                    semaphore.withPermit { process(resource, downloader, appSettings.serverUrl) }
                }
            }.awaitAll()
        }
        return Result.success()
    }

    private fun isUnmeteredNetwork(): Boolean {
        val manager = applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return false
        val network = manager.activeNetwork ?: return false
        val capabilities = manager.getNetworkCapabilities(network) ?: return false
        return capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
    }

    private suspend fun process(resource: com.freemind.courseraoffline.data.db.ResourceEntity, downloader: FileDownloader, baseUrl: String) {
        val now = System.currentTimeMillis()
        val current = dao.resource(resource.resourceId) ?: return
        if (current.state != ResourceState.QUEUED) return // cancelled while queued
        dao.upsertResource(current.copy(state = ResourceState.RUNNING, updatedAt = now))
        val destination = files.resourceFile(current.courseId, current.lessonId, current.resourceId, current.mime, current.name)
        val part = File(destination.parentFile, destination.name + ".part")
        try {
            // Batched progress reporting so the Downloads screen shows real bytes
            // instead of a permanent "pending…" (>=256 KB or >=5% delta).
            var lastReported = 0L
            // The NAS serves many concurrent crawler jobs and occasionally drops a
            // connection mid-stream ("unexpected end of stream"). Range resume makes
            // retries cheap, so retry transient transfer failures before giving up.
            var download: FileDownloader.Result? = null
            for (attempt in 1..MAX_TRANSFER_ATTEMPTS) {
                try {
                    download = downloader.download(                        remotePath = current.remotePath,
                        destination = destination,
                        existingPart = part,
                        existingEtag = current.etag,
                        existingLastModified = current.lastModified,
                        isCancelled = {
                            // Reflect per-item cancellation while running.
                            kotlinx.coroutines.runBlocking { dao.resource(current.resourceId)?.state } != ResourceState.RUNNING
                        },
                        onProgress = { done, total ->
                            if (total > 0 && (done - lastReported >= 256 * 1024 || done * 100 / total != lastReported * 100 / maxOf(total, 1L))) {
                                lastReported = done
                                kotlinx.coroutines.runBlocking {
                                    dao.resource(current.resourceId)?.let {
                                        if (it.state == ResourceState.RUNNING) {
                                            dao.upsertResource(
                                                it.copy(bytesTotal = total, bytesDownloaded = done, updatedAt = System.currentTimeMillis())
                                            )
                                        }
                                    }
                                }
                            }
                        },
                    )
                    break
                } catch (e: kotlinx.coroutines.CancellationException) {
                    throw e
                } catch (e: java.io.IOException) {
                    if (attempt == MAX_TRANSFER_ATTEMPTS) throw e
                    kotlinx.coroutines.delay(RETRY_DELAY_MS * attempt)
                }
            }
            val result = download ?: throw java.io.IOException("download produced no result")
            dao.upsertResource(
                current.copy(
                    state = ResourceState.DONE,
                    localPath = result.file.absolutePath,
                    bytesTotal = result.bytesTotal,
                    bytesDownloaded = result.bytesTotal,
                    etag = result.etag ?: current.etag,
                    lastModified = result.lastModified ?: current.lastModified,
                    error = null,
                    updatedAt = System.currentTimeMillis(),
                )
            )
            maybeDownloadCompanions(current, baseUrl, result)
        } catch (e: kotlinx.coroutines.CancellationException) {
            // The worker was cancelled/replaced (e.g. a new sync was enqueued):
            // requeue so the download resumes on the next run instead of dying.
            dao.upsertResource(
                current.copy(state = ResourceState.QUEUED, error = null, updatedAt = System.currentTimeMillis())
            )
            throw e
        } catch (e: Exception) {
            val cancelled = dao.resource(current.resourceId)?.state == ResourceState.CANCELLED
            dao.upsertResource(
                current.copy(
                    state = if (cancelled) ResourceState.REMOTE else ResourceState.FAILED,
                    error = if (cancelled) null else (e.message ?: e.javaClass.simpleName),
                    updatedAt = System.currentTimeMillis(),
                )
            )
            if (!cancelled) part.delete()
        }
    }

    /**
     * Subtitles are small and needed offline for every downloaded video: fetch them
     * through the subtitles endpoint (converted to VTT server-side) once the video is
     * done, and store them under a synthetic resource id (negative) so the video row
     * is never overwritten.
     */
    private suspend fun maybeDownloadCompanions(
        resource: com.freemind.courseraoffline.data.db.ResourceEntity,
        baseUrl: String,
        result: FileDownloader.Result,
    ) {
        if (resource.kind != "video") return
        val client = httpClient
        val now = System.currentTimeMillis()
        try {
            val response = client.newCall(
                okhttp3.Request.Builder()
                    .url(baseUrl.trimEnd('/') + "/api/library/lessons/${resource.lessonId}/subtitles")
                    .build()
            ).execute()
            response.use { resp ->
                if (!resp.isSuccessful) return
                val file = files.subtitlesFile(resource.courseId, resource.lessonId, resource.language)
                file.parentFile?.mkdirs()
                file.writeBytes(resp.body?.bytes() ?: return)
                dao.upsertResource(
                    com.freemind.courseraoffline.data.db.ResourceEntity(
                        resourceId = -resource.lessonId, // synthetic id for the lesson subtitle track
                        lessonId = resource.lessonId,
                        courseId = resource.courseId,
                        kind = "subtitle",
                        name = "subtitles",
                        language = resource.language,
                        mime = "text/vtt",
                        available = true,
                        remotePath = "/api/library/lessons/${resource.lessonId}/subtitles",
                        state = ResourceState.DONE,
                        localPath = file.absolutePath,
                        bytesTotal = file.length(),
                        bytesDownloaded = file.length(),
                        updatedAt = now,
                    )
                )
            }
        } catch (_: Exception) {
            // Subtitles are optional; skip gracefully.
        }
    }

    private fun createForegroundInfo(itemCount: Int): ForegroundInfo {
        SyncNotifications.ensureChannel(applicationContext)
        val notification = Notification.Builder(applicationContext, SyncNotifications.CHANNEL_ID)
            .setContentTitle("Syncing courses")
            .setContentText("$itemCount file(s) downloading")
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setOngoing(true)
            .build()
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(NOTIFICATION_ID, notification)
        }
    }

    companion object {
        const val UNIQUE_NAME = "content-sync"
        private const val NOTIFICATION_ID = 42
        private const val MAX_TRANSFER_ATTEMPTS = 3
        private const val RETRY_DELAY_MS = 2_000L

        /** Enqueue (or replace) the content sync run. */
        fun enqueue(context: Context, requireWifi: Boolean) {
            val request = androidx.work.OneTimeWorkRequest.Builder(SyncWorker::class.java)
                .setConstraints(
                    androidx.work.Constraints.Builder()
                        .setRequiredNetworkType(
                            if (requireWifi) androidx.work.NetworkType.UNMETERED
                            else androidx.work.NetworkType.CONNECTED
                        )
                        .build()
                )
                .build()
            WorkManager.getInstance(context).enqueueUniqueWork(
                UNIQUE_NAME,
                ExistingWorkPolicy.REPLACE,
                request,
            )
        }
    }
}
