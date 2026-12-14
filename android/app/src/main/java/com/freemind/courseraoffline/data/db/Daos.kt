package com.freemind.courseraoffline.data.db

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface CourseDao {
    @Upsert
    suspend fun upsertCourses(courses: List<CourseEntity>)

    @Upsert
    suspend fun upsertLessons(lessons: List<LessonEntity>)

    @Upsert
    suspend fun upsertResources(resources: List<ResourceEntity>)

    @Query("SELECT * FROM courses ORDER BY lastAccessed IS NOT NULL DESC, lastAccessed DESC, title")
    fun coursesFlow(): Flow<List<CourseEntity>>

    @Query("SELECT * FROM courses WHERE id = :courseId")
    suspend fun course(courseId: Int): CourseEntity?

    @Query("SELECT * FROM lessons WHERE courseId = :courseId ORDER BY position")
    fun lessonsFlow(courseId: Int): Flow<List<LessonEntity>>

    @Query("SELECT * FROM lessons WHERE lessonId = :lessonId")
    suspend fun lesson(lessonId: Int): LessonEntity?

    @Query("SELECT * FROM lessons WHERE courseId = :courseId")
    suspend fun lessonsForCourse(courseId: Int): List<LessonEntity>

    @Query("SELECT * FROM resources WHERE lessonId IN (:lessonIds)")
    suspend fun resourcesForLessons(lessonIds: List<Int>): List<ResourceEntity>

    @Query("SELECT * FROM resources WHERE lessonId = :lessonId")
    suspend fun resourcesForLesson(lessonId: Int): List<ResourceEntity>

    @Query("SELECT * FROM resources WHERE lessonId = :lessonId")
    fun resourcesForLessonFlow(lessonId: Int): Flow<List<ResourceEntity>>

    @Query("SELECT * FROM resources WHERE resourceId = :resourceId")
    suspend fun resource(resourceId: Int): ResourceEntity?

    @Query("SELECT * FROM resources WHERE resourceId IN (:ids)")
    suspend fun resourcesByIds(ids: List<Int>): List<ResourceEntity>

    @Query(
        "SELECT * FROM resources WHERE state IN ('QUEUED','RUNNING','FAILED','CANCELLED') " +
            "ORDER BY COALESCE(queuedAt, 0), resourceId"
    )
    fun downloadsFlow(): Flow<List<ResourceEntity>>

    @Query("SELECT * FROM resources WHERE state = 'DONE' ORDER BY updatedAt DESC")
    fun downloadedFlow(): Flow<List<ResourceEntity>>

    @Upsert
    suspend fun upsertResource(resource: ResourceEntity)

    /** Continue watching: started but not finished, most recent first. */
    @Query(
        "SELECT * FROM lessons WHERE localPositionSeconds > 0 AND localCompleted = 0 " +
            "ORDER BY localUpdatedAt DESC LIMIT 20"
    )
    fun continueWatchingFlow(): Flow<List<LessonEntity>>

    @Query("DELETE FROM resources WHERE lessonId = :lessonId AND kind = :kind")
    suspend fun deleteLessonResources(lessonId: Int, kind: String)

    @Query("DELETE FROM courses WHERE id = :courseId")
    suspend fun deleteCourse(courseId: Int)

    @Query("DELETE FROM lessons WHERE courseId = :courseId")
    suspend fun deleteLessonsForCourse(courseId: Int)

    @Query("DELETE FROM resources WHERE courseId = :courseId")
    suspend fun deleteResourcesForCourse(courseId: Int)
}

@Dao
interface SyncStateDao {
    @Upsert
    suspend fun put(state: SyncStateEntity)

    @Query("SELECT value FROM sync_state WHERE key = :key")
    suspend fun get(key: String): Long?
}

@Dao
interface PendingProgressDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(entry: PendingProgressEntity)

    @Query("SELECT * FROM pending_progress ORDER BY id")
    suspend fun all(): List<PendingProgressEntity>

    @Query("DELETE FROM pending_progress WHERE id IN (:ids)")
    suspend fun delete(ids: List<Int>)

    @Query("UPDATE pending_progress SET attempts = attempts + 1, lastError = :error WHERE id = :id")
    suspend fun recordFailure(id: Int, error: String)

    @Query("SELECT COUNT(*) FROM pending_progress")
    fun countFlow(): Flow<Int>
}
