package com.freemind.courseraoffline.download

import android.content.Context
import android.os.StatFs
import com.freemind.courseraoffline.data.db.AppDatabase
import com.freemind.courseraoffline.data.db.ResourceEntity
import com.freemind.courseraoffline.data.db.ResourceState
import com.freemind.courseraoffline.data.prefs.SettingsStore
import com.freemind.courseraoffline.data.repo.FileLayout
import okhttp3.OkHttpClient
import java.util.concurrent.TimeUnit

/** Enqueues and observes the phone-side download queue (Room is the source of truth). */
class DownloadQueue(
    private val db: AppDatabase,
    private val files: FileLayout,
    private val settings: SettingsStore,
) {
    private val dao get() = db.courseDao()

    fun downloadsFlow() = dao.downloadsFlow()

    fun downloadedFlow() = dao.downloadedFlow()

    /** Mark resources as queued and kick the sync worker via [SyncWorker.enqueue]. */
    suspend fun enqueue(resources: List<ResourceEntity>) {
        val now = System.currentTimeMillis()
        dao.upsertResources(
            resources.map {
                it.copy(state = ResourceState.QUEUED, queuedAt = now, error = null, updatedAt = now)
            }
        )
    }

    /** Re-queue resources (Retry). */
    suspend fun requeue(resources: List<ResourceEntity>) {
        val now = System.currentTimeMillis()
        dao.upsertResources(
            resources.map { it.copy(state = ResourceState.QUEUED, error = null, queuedAt = now, updatedAt = now) }
        )
    }

    suspend fun cancel(resourceId: Int) {
        val resource = dao.resource(resourceId) ?: return
        val updated = resource.copy(
            state = if (resource.state == ResourceState.RUNNING) ResourceState.CANCELLED else ResourceState.REMOTE,
            error = if (resource.state == ResourceState.RUNNING) null else resource.error,
            updatedAt = System.currentTimeMillis(),
        )
        dao.upsertResource(updated)
        resource.localPath?.let { path ->
            java.io.File(path).takeIf { it.isFile }?.delete()
            java.io.File(path + ".part").delete()
        }
        if (resource.state != ResourceState.RUNNING) {
            // Fully removed from queue (was not running): reset to remote.
            dao.upsertResource(updated.copy(state = ResourceState.REMOTE, localPath = null))
        }
    }

    suspend fun deleteDownloaded(resourceId: Int) {
        val resource = dao.resource(resourceId) ?: return
        resource.localPath?.let { java.io.File(it).takeIf { f -> f.isFile }?.delete() }
        dao.upsertResource(
            resource.copy(
                state = ResourceState.REMOTE,
                localPath = null,
                bytesTotal = 0,
                bytesDownloaded = 0,
                etag = null,
                lastModified = null,
                error = null,
                updatedAt = System.currentTimeMillis(),
            )
        )
    }

    suspend fun deleteCourseDownloads(courseId: Int) {
        val lessons = dao.lessonsForCourse(courseId)
        val resources = dao.resourcesForLessons(lessons.map { it.lessonId })
        for (resource in resources) deleteDownloaded(resource.resourceId)
        dao.deleteLessonsForCourse(courseId)
        dao.deleteResourcesForCourse(courseId)
        dao.deleteCourse(courseId)
        files.courseDir(courseId).deleteRecursively()
    }

    fun freeStorageBytes(): Long {
        val stat = StatFs(files.usageBytes().let { android.os.Environment.getDataDirectory().absolutePath })
        return stat.availableBytes
    }

    fun hasEnoughSpace(requiredBytes: Long): Boolean = freeStorageBytes() > requiredBytes + MIN_FREE_HEADROOM

    companion object {
        private const val MIN_FREE_HEADROOM = 100L * 1024 * 1024 // keep 100 MB free

        fun defaultClient(): OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .build()
    }
}
