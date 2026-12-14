package com.freemind.courseraoffline.data.db

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

/** Download state of a single resource on the phone. */
object ResourceState {
    const val REMOTE = "REMOTE" // exists on the NAS only
    const val QUEUED = "QUEUED"
    const val RUNNING = "RUNNING"
    const val DONE = "DONE"
    const val FAILED = "FAILED"
    const val CANCELLED = "CANCELLED"
}

@Entity(tableName = "courses")
data class CourseEntity(
    @PrimaryKey val id: Int,
    val slug: String,
    val title: String,
    val description: String,
    val kind: String,
    val collectionSlug: String,
    val collectionTitle: String,
    val artworkUrl: String?,
    val artworkFile: String?, // local cached artwork path once synced
    val moduleCount: Int,
    val lessonCount: Int,
    val completedCount: Int,
    val progressPercent: Double,
    val lastLessonId: Int?,
    val lastAccessed: Long?,
    val updatedAt: Long,
)

@Entity(
    tableName = "lessons",
    indices = [Index("courseId")],
)
data class LessonEntity(
    @PrimaryKey val lessonId: Int,
    val courseId: Int,
    val moduleTitle: String,
    val title: String,
    val lessonType: String,
    val position: Int,
    val duration: Double?,
    val hasSubtitles: Boolean,
    /** Server-side progress as of the last sync. */
    val serverPositionSeconds: Double = 0.0,
    val serverCompleted: Boolean = false,
    val serverUpdatedAt: Long? = null,
    /** Local playback state (source of truth while offline). */
    val localPositionSeconds: Double = 0.0,
    val localCompleted: Boolean = false,
    val localUpdatedAt: Long? = null,
)

@Entity(
    tableName = "resources",
    indices = [Index("lessonId"), Index(value = ["state", "queuedAt"])],
)
data class ResourceEntity(
    @PrimaryKey val resourceId: Int,
    val lessonId: Int,
    val courseId: Int,
    val kind: String, // video / audio / subtitle / reading / asset
    val name: String,
    val language: String,
    val mime: String,
    val available: Boolean,
    /** URL path on the NAS, e.g. /api/library/resources/123/file */
    val remotePath: String,
    val state: String = ResourceState.REMOTE,
    val localPath: String? = null,
    val bytesTotal: Long = 0,
    val bytesDownloaded: Long = 0,
    val etag: String? = null,
    val lastModified: String? = null,
    val queuedAt: Long? = null,
    val workId: String? = null,
    val error: String? = null,
    val updatedAt: Long = 0,
)

@Entity(
    tableName = "pending_progress",
    indices = [Index("lessonId")],
)
data class PendingProgressEntity(
    @PrimaryKey(autoGenerate = true) val id: Int = 0,
    val lessonId: Int,
    val completed: Boolean,
    val positionSeconds: Double,
    val localUpdatedAt: Long,
    /** Server updated_at captured when this change was made; null when offline. */
    val baseServerUpdatedAt: Long? = null,
    val attempts: Int = 0,
    val lastError: String? = null,
)

@Entity(tableName = "sync_state")
data class SyncStateEntity(
    @PrimaryKey val key: String,
    val value: Long,
)

object SyncKeys {
    const val LAST_CONTENT_SYNC = "last_content_sync"
    const val LAST_PROGRESS_SYNC = "last_progress_sync"
}
