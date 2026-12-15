package com.freemind.courseraoffline.data.repo

import android.content.Context
import com.freemind.courseraoffline.data.api.CourseDetailOut
import com.freemind.courseraoffline.data.api.CourseSummaryOut
import com.freemind.courseraoffline.data.api.CourseraApi
import com.freemind.courseraoffline.data.db.AppDatabase
import com.freemind.courseraoffline.data.db.CourseDao
import com.freemind.courseraoffline.data.db.CourseEntity
import com.freemind.courseraoffline.data.db.LessonEntity
import com.freemind.courseraoffline.data.db.ResourceEntity
import com.freemind.courseraoffline.data.db.ResourceState
import com.freemind.courseraoffline.data.db.SyncKeys
import com.freemind.courseraoffline.data.db.SyncStateDao
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import java.io.File
import java.time.Instant

/**
 * Keeps the Room catalog in sync with the NAS catalog. The NAS is the master;
 * Room is the offline replica. Server progress never overwrites newer local state.
 */
class LibraryRepository(
    private val api: CourseraApi,
    private val dao: CourseDao,
    private val syncState: SyncStateDao,
    private val files: FileLayout,
) {
    /** Groups a NAS course detail into flat Room rows. */
    internal fun toEntities(detail: CourseDetailOut, now: Long): CatalogRows {
        val courses = listOf(detail.toEntity(now))
        val lessons = mutableListOf<LessonEntity>()
        val resources = mutableListOf<ResourceEntity>()
        for (module in detail.modules) {
            for (lesson in module.lessons) {
                lessons.add(
                    LessonEntity(
                        lessonId = lesson.id,
                        courseId = detail.id,
                        moduleTitle = module.title,
                        title = lesson.title,
                        lessonType = lesson.lessonType,
                        position = lesson.position,
                        duration = lesson.duration,
                        hasSubtitles = lesson.hasSubtitles,
                        serverPositionSeconds = lesson.progress.positionSeconds,
                        serverCompleted = lesson.progress.completed,
                        serverUpdatedAt = parseTimestamp(lesson.progress.updatedAt),
                    )
                )
                for (resource in lesson.resources) {
                    if (!resource.available) continue
                    resources.add(
                        ResourceEntity(
                            resourceId = resource.id,
                            lessonId = lesson.id,
                            courseId = detail.id,
                            kind = resource.kind,
                            name = resource.name,
                            language = resource.language,
                            mime = resource.mime,
                            available = true,
                            remotePath = "/api/library/resources/${resource.id}/file",
                            // A resource already downloaded on the phone keeps its state.
                            state = ResourceState.REMOTE,
                            updatedAt = now,
                        )
                    )
                }
            }
        }
        return CatalogRows(courses, lessons, resources)
    }

    /** Refresh the whole catalog and merge it with local download state. */
    suspend fun refreshCatalog(): Int {
        val list = api.courses(limit = 500)
        val now = System.currentTimeMillis()
        var updated = 0
        for (summary in list.courses) {
            try {
                val detail = api.course(summary.id)
                mergeCourse(detail, now)
                updated++
            } catch (_: Exception) {
                // One unreachable course must not abort the whole sync.
            }
        }
        syncState.put(SyncStateHolder.syncState(SyncKeys.LAST_CONTENT_SYNC, now))
        return updated
    }

    /** Refresh one course and merge with local state. */
    suspend fun refreshCourse(courseId: Int): Boolean = try {
        mergeCourse(api.course(courseId), System.currentTimeMillis())
        true
    } catch (_: Exception) {
        false
    }

    private suspend fun mergeCourse(detail: CourseDetailOut, now: Long) {
        val rows = toEntities(detail, now)
        // Preserve local download state: keep localPath/state for resources already on phone.
        val existingLessonIds = rows.lessons.map { it.lessonId }
        val existing = if (existingLessonIds.isEmpty()) {
            emptyList()
        } else {
            dao.resourcesForLessons(existingLessonIds)
        }
        val byId = existing.associateBy { it.resourceId }
        val merged = rows.resources.map { resource ->
            val prior = byId[resource.resourceId]
            if (prior != null && prior.state != ResourceState.REMOTE) {
                resource.copy(
                    state = prior.state,
                    localPath = prior.localPath,
                    bytesTotal = prior.bytesTotal,
                    bytesDownloaded = prior.bytesDownloaded,
                    etag = prior.etag,
                    lastModified = prior.lastModified,
                    queuedAt = prior.queuedAt,
                    error = prior.error,
                )
            } else {
                resource
            }
        }
        // Preserve local playback state on lessons.
        val priorLessons = dao.lessonsForCourse(detail.id).associateBy { it.lessonId }
        val mergedLessons = rows.lessons.map { lesson ->
            val prior = priorLessons[lesson.lessonId]
            if (prior != null) lesson.copy(
                localPositionSeconds = prior.localPositionSeconds,
                localCompleted = prior.localCompleted,
                localUpdatedAt = prior.localUpdatedAt,
            ) else lesson
        }
        dao.upsertCourses(rows.courses)
        dao.upsertLessons(mergedLessons)
        dao.upsertResources(merged)
    }

    suspend fun markArtworkDownloaded(courseId: Int, file: File) {
        dao.course(courseId)?.let {
            dao.upsertCourses(listOf(it.copy(artworkFile = file.absolutePath)))
        }
    }

    /**
     * Queue every downloadable resource of the given courses for phone sync
     * (used by "Sync all courses to phone" on a program). Returns the number
     * of resources queued.
     */
    suspend fun enqueueWholeCourses(
        courseIds: List<Int>,
        videoOnly: Boolean,
        queue: com.freemind.courseraoffline.download.DownloadQueue,
    ): Int {
        var queued = 0
        for (courseId in courseIds) {
            // Refresh first so freshly downloaded NAS courses appear without a manual sync.
            refreshCourse(courseId)
            val lessons = dao.lessonsForCourse(courseId)
            if (lessons.isEmpty()) continue
            val resources = dao.resourcesForLessons(lessons.map { it.lessonId })
            val selection = com.freemind.courseraoffline.download.SelectionEstimator.select(
                lessons.associate { it.lessonId to resources.filter { r -> r.lessonId == it.lessonId } },
                lessons.map { it.lessonId }.toSet(),
                videoOnly,
            )
            if (selection.resources.isNotEmpty()) {
                queue.enqueue(selection.resources)
                queued += selection.resources.size
            }
        }
        return queued
    }
}

data class CatalogRows(
    val courses: List<CourseEntity>,
    val lessons: List<LessonEntity>,
    val resources: List<ResourceEntity>,
)

internal object SyncStateHolder {
    fun syncState(key: String, value: Long) = com.freemind.courseraoffline.data.db.SyncStateEntity(key, value)
}

/** File layout for downloaded content, app-private storage. */
class FileLayout(private val context: Context) {
    private val root: File
        get() = File(context.filesDir, "library").apply { mkdirs() }

    fun courseDir(courseId: Int): File = File(root, courseId.toString()).apply { mkdirs() }

    fun lessonDir(courseId: Int, lessonId: Int): File =
        File(courseDir(courseId), lessonId.toString()).apply { mkdirs() }

    fun resourceFile(courseId: Int, lessonId: Int, resourceId: Int, mime: String, name: String): File {
        val ext = extensionFor(mime, name)
        return File(lessonDir(courseId, lessonId), "$resourceId$ext")
    }

    fun artworkFile(courseId: Int): File = File(courseDir(courseId), "artwork.jpg")

    fun subtitlesFile(courseId: Int, lessonId: Int, language: String): File =
        File(lessonDir(courseId, lessonId), "subtitles-${language.ifBlank { "en" }}.vtt")

    fun readingFile(courseId: Int, lessonId: Int): File =
        File(lessonDir(courseId, lessonId), "reading.html")

    fun transcriptFile(courseId: Int, lessonId: Int): File =
        File(lessonDir(courseId, lessonId), "transcript.txt")

    fun assetsDir(courseId: Int, lessonId: Int): File =
        File(lessonDir(courseId, lessonId), "assets").apply { mkdirs() }

    fun usageBytes(): Long = root.walkBottomUp().filter { it.isFile }.sumOf { it.length() }

    private fun extensionFor(mime: String, name: String): String {
        val fromName = name.substringAfterLast('.', "")
        if (fromName.length in 2..5) return ".$fromName"
        return when {
            mime.startsWith("video/") -> ".mp4"
            mime.startsWith("audio/") -> ".mp3"
            mime.contains("vtt") -> ".vtt"
            mime.contains("html") -> ".html"
            else -> ""
        }
    }
}

internal fun CourseSummaryOut.toEntity(now: Long) = CourseEntity(
    id = id,
    slug = slug,
    title = title,
    description = description,
    kind = kind,
    collectionSlug = collectionSlug,
    collectionTitle = collectionTitle,
    artworkUrl = artworkUrl,
    artworkFile = null,
    moduleCount = moduleCount,
    lessonCount = lessonCount,
    completedCount = completedCount,
    progressPercent = progressPercent,
    lastLessonId = lastLessonId,
    lastAccessed = lastAccessed?.let { parseTimestamp(it) },
    updatedAt = now,
)

internal fun CourseDetailOut.toEntity(now: Long) = CourseSummaryOut(
    id = id,
    slug = slug,
    title = title,
    description = description,
    kind = kind,
    collectionSlug = collectionSlug,
    collectionTitle = collectionTitle,
    artworkUrl = artworkUrl,
    sourceUrl = sourceUrl,
    moduleCount = moduleCount,
    lessonCount = lessonCount,
    groupCount = groupCount,
    completedCount = completedCount,
    progressPercent = progressPercent,
    lastLessonId = lastLessonId,
    lastAccessed = lastAccessed,
).toEntity(now)

internal fun parseTimestamp(value: String?): Long? = try {
    value?.let { Instant.parse(it).toEpochMilli() }
} catch (_: Exception) {
    null
}
