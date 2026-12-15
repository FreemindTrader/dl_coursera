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

// ---- My Courses (mirrors the web MyCoursesPage data layer) --------------------

@Serializable
data class AuthStatusOut(
    @SerialName("cookies_path") val cookiesPath: String = "",
    @SerialName("cookies_exists") val cookiesExists: Boolean = false,
    val authenticated: Boolean = false,
    @SerialName("user_id") val userId: String? = null,
    val error: String? = null,
    @SerialName("login_in_progress") val loginInProgress: Boolean = false,
    @SerialName("validated_at") val validatedAt: String? = null,
    @SerialName("expires_at") val expiresAt: Long? = null,
)

@Serializable
data class EnrolledCourseOut(
    val id: String,
    val slug: String,
    val title: String,
    val description: String = "",
    @SerialName("partner_name") val partnerName: String? = null,
    @SerialName("in_library") val inLibrary: Boolean = false,
)

@Serializable
data class EnrolledProgramOut(
    val slug: String,
    val title: String,
    val description: String = "",
    @SerialName("photo_url") val photoUrl: String? = null,
    @SerialName("partner_name") val partnerName: String? = null,
    @SerialName("course_count") val courseCount: Int = 0,
    @SerialName("in_library_courses") val inLibraryCourses: Int = 0,
    val courses: List<EnrolledCourseOut> = emptyList(),
)

@Serializable
data class EnrolledOut(
    val authenticated: Boolean = false,
    val error: String? = null,
    val courses: List<EnrolledCourseOut> = emptyList(),
    val programs: List<EnrolledProgramOut> = emptyList(),
)

@Serializable
data class ProgramOut(
    @SerialName("collection_slug") val collectionSlug: String,
    val title: String,
    @SerialName("course_count") val courseCount: Int = 0,
    @SerialName("artwork_url") val artworkUrl: String? = null,
    @SerialName("lesson_count") val lessonCount: Int = 0,
    @SerialName("completed_count") val completedCount: Int = 0,
    @SerialName("progress_percent") val progressPercent: Double = 0.0,
    @SerialName("last_accessed") val lastAccessed: String? = null,
    val courses: List<CourseSummaryOut> = emptyList(),
)

@Serializable
data class ProgramListOut(
    val programs: List<ProgramOut> = emptyList(),
    val total: Int = 0,
)

@Serializable
data class DownloadJobOut(
    val id: Int,
    val slug: String,
    val url: String,
    val spec: Boolean = false,
    val status: String,
    val progress: Double = 0.0,
    val message: String = "",
    val error: String = "",
    @SerialName("created_at") val createdAt: String = "",
    @SerialName("started_at") val startedAt: String? = null,
    @SerialName("finished_at") val finishedAt: String? = null,
)

@Serializable
data class DownloadOptionsIn(
    val quizzes: Boolean = false,
    @SerialName("reading_audio") val readingAudio: Boolean = false,
    val subtitles: String = "en",
)

@Serializable
data class DownloadCreateIn(
    val url: String,
    val options: DownloadOptionsIn = DownloadOptionsIn(),
)

@Serializable
data class SettingsOut(
    @SerialName("library_root") val libraryRoot: String = "",
    @SerialName("media_root") val mediaRoot: String = "",
    @SerialName("cookies_path") val cookiesPath: String = "",
    @SerialName("cookies_exists") val cookiesExists: Boolean = false,
    @SerialName("download_dir") val downloadDir: String = "",
    @SerialName("downloader_python") val downloaderPython: String = "",
    @SerialName("subtitle_languages") val subtitleLanguages: String = "en",
    @SerialName("download_quizzes") val downloadQuizzes: String = "false",
    @SerialName("download_reading_audio") val downloadReadingAudio: String = "false",
    @SerialName("playback_speed") val playbackSpeed: String = "1",
)

// ---- Device key authentication (pair once on LAN, sign challenges anywhere) ----

@Serializable
data class DevicePairIn(
    val name: String = "",
)

@Serializable
data class DevicePairOut(
    @SerialName("device_id") val deviceId: Int,
    val name: String = "",
    @SerialName("private_key_pem") val privateKeyPem: String,
    @SerialName("public_key_pem") val publicKeyPem: String = "",
    @SerialName("created_at") val createdAt: String = "",
)

@Serializable
data class DeviceChallengeIn(
    @SerialName("device_id") val deviceId: Int,
)

@Serializable
data class DeviceChallengeOut(
    val nonce: String,
    @SerialName("expires_in_seconds") val expiresInSeconds: Int = 120,
)

@Serializable
data class DeviceVerifyIn(
    @SerialName("device_id") val deviceId: Int,
    val nonce: String,
    @SerialName("signature_b64") val signatureB64: String,
)

@Serializable
data class DeviceVerifyOut(
    @SerialName("device_id") val deviceId: Int,
    val token: String,
    @SerialName("expires_at") val expiresAt: String = "",
)
