package com.freemind.courseraoffline.ui.courses

import com.freemind.courseraoffline.data.api.CourseSummaryOut
import com.freemind.courseraoffline.data.api.DownloadJobOut
import com.freemind.courseraoffline.data.api.EnrolledCourseOut
import com.freemind.courseraoffline.data.api.EnrolledProgramOut
import com.freemind.courseraoffline.data.api.ProgramOut
import com.freemind.courseraoffline.data.db.CourseEntity

/**
 * Pure Kotlin port of the web dashboard model (offline_platform/frontend/src/lib/
 * courseStates.ts and the program logic in MyCoursesPage.tsx) so the Android app
 * renders exactly the same sections, states and actions as the web app.
 */

enum class CourseCardState {
    AVAILABLE, DOWNLOADING, PREPARING, FAILED, NOT_STARTED, IN_PROGRESS, COMPLETED,
}

fun stateLabel(state: CourseCardState): String = when (state) {
    CourseCardState.AVAILABLE -> "Available to download"
    CourseCardState.DOWNLOADING -> "Downloading"
    CourseCardState.PREPARING -> "Preparing course…"
    CourseCardState.FAILED -> "Download failed"
    CourseCardState.NOT_STARTED, CourseCardState.IN_PROGRESS -> "Downloaded"
    CourseCardState.COMPLETED -> "Completed"
}

data class CourseCard(
    val slug: String,
    val title: String,
    val description: String,
    val partnerName: String?,
    val state: CourseCardState,
    val downloadProgress: Double,
    val learningProgress: Double,
    val localCourseId: Int?,
    val lastLessonId: Int?,
    val jobId: Int?,
    val jobStatus: String?,
    val jobMessage: String?,
    val enrolled: Boolean,
)

/** Maps a cached Room course to the server summary shape used by the web model. */
fun courseSummaryFromEntity(course: CourseEntity): CourseSummaryOut = CourseSummaryOut(
    id = course.id,
    slug = course.slug,
    title = course.title,
    description = course.description,
    kind = course.kind,
    collectionSlug = course.collectionSlug,
    collectionTitle = course.collectionTitle,
    artworkUrl = course.artworkUrl,
    moduleCount = course.moduleCount,
    lessonCount = course.lessonCount,
    completedCount = course.completedCount,
    progressPercent = course.progressPercent,
    lastLessonId = course.lastLessonId,
)

private fun cardFromEnrolled(
    enrolled: EnrolledCourseOut,
    courses: List<CourseSummaryOut>,
    jobs: List<DownloadJobOut>,
): CourseCard {
    val local = courses.firstOrNull { it.slug == enrolled.slug }
    // Web matches the FIRST job with this slug (jobs are listed newest-first).
    val job = jobs.firstOrNull { it.slug == enrolled.slug }
    val learning = local?.progressPercent ?: 0.0

    val state = when {
        local != null -> when {
            learning >= 100.0 -> CourseCardState.COMPLETED
            local.completedCount > 0 -> CourseCardState.IN_PROGRESS
            else -> CourseCardState.NOT_STARTED
        }
        job != null && job.status in setOf("queued", "running") -> CourseCardState.DOWNLOADING
        job != null && (job.status == "importing" || job.status == "completed") -> CourseCardState.PREPARING
        job != null && (job.status == "failed" || job.status == "cancelled") -> CourseCardState.FAILED
        else -> CourseCardState.AVAILABLE
    }

    return CourseCard(
        slug = enrolled.slug,
        title = enrolled.title,
        description = enrolled.description,
        partnerName = enrolled.partnerName,
        state = state,
        downloadProgress = job?.progress ?: 0.0,
        learningProgress = learning,
        localCourseId = local?.id,
        lastLessonId = local?.lastLessonId,
        jobId = job?.id,
        jobStatus = job?.status,
        jobMessage = job?.message,
        enrolled = true,
    )
}

private fun cardFromLocal(course: CourseSummaryOut): CourseCard = CourseCard(
    slug = course.slug,
    title = course.title,
    description = course.description,
    partnerName = course.collectionTitle.ifBlank { null },
    state = when {
        course.progressPercent >= 100.0 -> CourseCardState.COMPLETED
        course.completedCount > 0 -> CourseCardState.IN_PROGRESS
        else -> CourseCardState.NOT_STARTED
    },
    downloadProgress = 100.0,
    learningProgress = course.progressPercent,
    localCourseId = course.id,
    lastLessonId = course.lastLessonId,
    jobId = null,
    jobStatus = null,
    jobMessage = null,
    enrolled = false,
)

object CourseCardModel {

    data class Cards(
        val enrolledCards: List<CourseCard>,
        val localOnlyCards: List<CourseCard>,
    )

    fun buildCourseCards(
        enrolled: List<EnrolledCourseOut>,
        courses: List<CourseSummaryOut>,
        jobs: List<DownloadJobOut>,
    ): Cards {
        val enrolledSlugs = enrolled.map { it.slug }.toSet()
        return Cards(
            enrolledCards = enrolled.map { cardFromEnrolled(it, courses, jobs) },
            localOnlyCards = courses.filter { it.slug !in enrolledSlugs }.map { cardFromLocal(it) },
        )
    }
}

data class ProgramGroup(
    val collectionSlug: String,
    val title: String,
    val courses: List<CourseSummaryOut>,
) {
    val courseCount: Int get() = courses.size
    val lessonCount: Int get() = courses.sumOf { it.lessonCount }
    val completedCount: Int get() = courses.sumOf { it.completedCount }
    val progressPercent: Double
        get() = if (lessonCount > 0) completedCount * 100.0 / lessonCount else 0.0
}

object ProgramModel {

    /**
     * Programs in the local library. Uses the NAS program list when reachable;
     * otherwise falls back to grouping the cached Room courses by collection so
     * the section still renders offline.
     */
    fun localPrograms(serverPrograms: List<ProgramOut>?, roomCourses: List<CourseEntity>): List<ProgramGroup> {
        if (serverPrograms != null) {
            return serverPrograms.map { program ->
                ProgramGroup(
                    collectionSlug = program.collectionSlug,
                    title = program.title,
                    courses = program.courses,
                )
            }
        }
        return roomCourses
            .filter { it.collectionSlug.isNotBlank() }
            .groupBy { it.collectionSlug }
            .map { (slug, courses) ->
                ProgramGroup(
                    collectionSlug = slug,
                    title = courses.firstOrNull()?.collectionTitle ?: slug,
                    courses = courses.sortedBy { it.id }.map { courseSummaryFromEntity(it) },
                )
            }
            .sortedBy { it.title }
    }

    /**
     * Port of the web `onlinePrograms` selection: enrolled specializations/certificates
     * that are not in the local library yet. Coursera only reports one course membership
     * for progressive enrollments, so each enrolled course is expanded into its containing
     * programs; only programs whose entry (first) course is enrolled are shown, deduped
     * by title against local programs.
     */
    fun onlinePrograms(
        enrolledPrograms: List<EnrolledProgramOut>,
        localProgramSlugs: Set<String>,
        localProgramTitles: Set<String>,
        enrolledSlugs: Set<String>,
    ): List<EnrolledProgramOut> {
        val candidates = enrolledPrograms
            .filter { it.slug !in localProgramSlugs }
            .filter { it.inLibraryCourses < it.courseCount }
            .filter { it.courses.isNotEmpty() && it.courses.first().slug in enrolledSlugs }
            .sortedWith(compareByDescending<EnrolledProgramOut> { it.inLibraryCourses }.thenByDescending { it.courseCount })
        val seenTitles = localProgramTitles.toMutableSet()
        return candidates.filter { program ->
            val title = program.title.trim().lowercase()
            if (title in seenTitles) false else {
                seenTitles.add(title)
                true
            }
        }
    }

    /** Slugs of the member courses of the local programs (web `programSlugs`). */
    fun memberCourseSlugs(programs: List<ProgramGroup>): Set<String> =
        programs.flatMap { group -> group.courses.map { it.slug } }.toSet()
}
