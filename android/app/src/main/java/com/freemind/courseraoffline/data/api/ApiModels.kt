package com.freemind.courseraoffline.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * DTOs mirroring the verified backend contract (android/docs/API-CONTRACT.md).
 * Field names match the FastAPI JSON exactly.
 */
@Serializable
data class HealthOut(
    val status: String,
    val version: String,
    val database: Boolean,
    @SerialName("library_root") val libraryRoot: String,
    @SerialName("library_root_exists") val libraryRootExists: Boolean,
    val courses: Int,
    val lessons: Int,
)

@Serializable
data class ProgressOut(
    val completed: Boolean = false,
    @SerialName("position_seconds") val positionSeconds: Double = 0.0,
    @SerialName("updated_at") val updatedAt: String? = null,
)

@Serializable
data class ResourceOut(
    val id: Int,
    val kind: String,
    val name: String = "",
    val language: String = "",
    val mime: String = "",
    val available: Boolean,
)

@Serializable
data class LessonOut(
    val id: Int,
    @SerialName("module_id") val moduleId: Int,
    val title: String,
    @SerialName("group_title") val groupTitle: String = "",
    @SerialName("lesson_type") val lessonType: String,
    val position: Int,
    val duration: Double? = null,
    val available: Boolean,
    @SerialName("has_subtitles") val hasSubtitles: Boolean = false,
    val progress: ProgressOut = ProgressOut(),
    val resources: List<ResourceOut> = emptyList(),
)

@Serializable
data class ModuleOut(
    val title: String,
    val description: String = "",
    val position: Int = 0,
    val lessons: List<LessonOut> = emptyList(),
)

@Serializable
data class CourseSummaryOut(
    val id: Int,
    val slug: String,
    val title: String,
    val description: String = "",
    val kind: String = "course",
    @SerialName("collection_slug") val collectionSlug: String = "",
    @SerialName("collection_title") val collectionTitle: String = "",
    @SerialName("artwork_url") val artworkUrl: String? = null,
    @SerialName("source_url") val sourceUrl: String = "",
    @SerialName("module_count") val moduleCount: Int = 0,
    @SerialName("lesson_count") val lessonCount: Int = 0,
    @SerialName("group_count") val groupCount: Int = 0,
    @SerialName("completed_count") val completedCount: Int = 0,
    @SerialName("progress_percent") val progressPercent: Double = 0.0,
    @SerialName("last_lesson_id") val lastLessonId: Int? = null,
    @SerialName("last_accessed") val lastAccessed: String? = null,
)

@Serializable
data class CourseDetailOut(
    val id: Int,
    val slug: String,
    val title: String,
    val description: String = "",
    val kind: String = "course",
    @SerialName("collection_slug") val collectionSlug: String = "",
    @SerialName("collection_title") val collectionTitle: String = "",
    @SerialName("artwork_url") val artworkUrl: String? = null,
    @SerialName("source_url") val sourceUrl: String = "",
    @SerialName("module_count") val moduleCount: Int = 0,
    @SerialName("lesson_count") val lessonCount: Int = 0,
    @SerialName("group_count") val groupCount: Int = 0,
    @SerialName("completed_count") val completedCount: Int = 0,
    @SerialName("progress_percent") val progressPercent: Double = 0.0,
    @SerialName("last_lesson_id") val lastLessonId: Int? = null,
    @SerialName("last_accessed") val lastAccessed: String? = null,
    val modules: List<ModuleOut> = emptyList(),
)

@Serializable
data class CourseListOut(
    val courses: List<CourseSummaryOut>,
    val total: Int,
)

@Serializable
data class ProgressUpdate(
    val completed: Boolean? = null,
    @SerialName("position_seconds") val positionSeconds: Double? = null,
)

@Serializable
data class CourseProgressOut(
    @SerialName("course_id") val courseId: Int,
    @SerialName("completed_count") val completedCount: Int,
    @SerialName("lesson_count") val lessonCount: Int,
    @SerialName("progress_percent") val progressPercent: Double,
    @SerialName("last_lesson_id") val lastLessonId: Int? = null,
    @SerialName("last_accessed") val lastAccessed: String? = null,
)
