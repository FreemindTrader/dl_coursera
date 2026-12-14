package com.freemind.courseraoffline.progress

import com.freemind.courseraoffline.data.api.CourseraApi
import com.freemind.courseraoffline.data.api.ProgressUpdate
import com.freemind.courseraoffline.data.db.AppDatabase
import com.freemind.courseraoffline.data.db.LessonEntity
import com.freemind.courseraoffline.data.db.PendingProgressEntity
import com.freemind.courseraoffline.data.db.SyncKeys
import com.freemind.courseraoffline.data.db.SyncStateEntity
import com.freemind.courseraoffline.data.repo.parseTimestamp

/**
 * Pushes offline progress changes to the NAS on reconnect and applies the
 * reconciliation policy. Each pending entry is one idempotent PUT.
 */
class ProgressSyncer(private val api: CourseraApi, private val db: AppDatabase) {

    /** Queue a local playback change while offline (called by the player). */
    suspend fun recordChange(
        lesson: LessonEntity,
        completed: Boolean,
        positionSeconds: Double,
    ) {
        val now = System.currentTimeMillis()
        db.courseDao().upsertLessons(
            listOf(
                lesson.copy(
                    localCompleted = completed,
                    localPositionSeconds = positionSeconds,
                    localUpdatedAt = now,
                )
            )
        )
        db.pendingProgressDao().insert(
            PendingProgressEntity(
                lessonId = lesson.lessonId,
                completed = completed,
                positionSeconds = positionSeconds,
                localUpdatedAt = now,
                baseServerUpdatedAt = lesson.serverUpdatedAt,
            )
        )
    }

    /**
     * Flush pending changes. Returns the number of synced entries.
     * Failures stay queued (attempts counter) for the next run.
     */
    suspend fun syncPending(): Int {
        val dao = db.pendingProgressDao()
        val pending = dao.all()
        var synced = 0
        for (entry in pending) {
            try {
                val server = try {
                    api.lessonProgress(entry.lessonId)
                } catch (_: Exception) {
                    null
                }
                val serverState = server?.let {
                    PlaybackState(
                        completed = it.completed,
                        positionSeconds = it.positionSeconds,
                        updatedAtMs = parseTimestamp(it.updatedAt),
                    )
                }
                val decision = ProgressReconciler.reconcile(
                    local = PlaybackState(entry.completed, entry.positionSeconds, entry.localUpdatedAt),
                    server = serverState,
                )
                if (decision.pushLocal) {
                    api.putLessonProgress(
                        entry.lessonId,
                        ProgressUpdate(
                            completed = decision.finalLocal.completed,
                            positionSeconds = decision.finalLocal.positionSeconds,
                        ),
                    )
                }
                // Apply the reconciled state locally either way.
                db.courseDao().lesson(entry.lessonId)?.let { lesson ->
                    db.courseDao().upsertLessons(
                        listOf(
                            lesson.copy(
                                localCompleted = decision.finalLocal.completed,
                                localPositionSeconds = decision.finalLocal.positionSeconds,
                                localUpdatedAt = decision.finalLocal.updatedAtMs ?: lesson.localUpdatedAt,
                                serverCompleted = decision.finalLocal.completed,
                                serverPositionSeconds = decision.finalLocal.positionSeconds,
                            )
                        )
                    )
                }
                dao.delete(listOf(entry.id))
                synced++
            } catch (e: Exception) {
                dao.recordFailure(entry.id, e.message ?: "sync failed")
            }
        }
        db.syncStateDao().put(SyncStateEntity(SyncKeys.LAST_PROGRESS_SYNC, System.currentTimeMillis()))
        return synced
    }
}
