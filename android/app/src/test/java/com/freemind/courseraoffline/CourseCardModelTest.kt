package com.freemind.courseraoffline

import com.freemind.courseraoffline.data.api.CourseSummaryOut
import com.freemind.courseraoffline.data.api.DownloadJobOut
import com.freemind.courseraoffline.data.api.EnrolledCourseOut
import com.freemind.courseraoffline.data.api.EnrolledProgramOut
import com.freemind.courseraoffline.data.api.ProgramOut
import com.freemind.courseraoffline.data.db.CourseEntity
import com.freemind.courseraoffline.ui.courses.CourseCardModel
import com.freemind.courseraoffline.ui.courses.CourseCardState
import com.freemind.courseraoffline.ui.courses.ProgramModel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Parity tests for the Kotlin port of the web dashboard model
 * (frontend/src/lib/courseStates.ts + MyCoursesPage.tsx program logic).
 */
class CourseCardModelTest {

    private fun enrolled(slug: String) = EnrolledCourseOut(id = "x", slug = slug, title = slug)

    private fun summary(slug: String, id: Int = 1, completed: Int = 0, lessons: Int = 10, progress: Double = 0.0) =
        CourseSummaryOut(
            id = id, slug = slug, title = slug, completedCount = completed,
            lessonCount = lessons, progressPercent = progress,
        )

    private fun job(id: Int, slug: String, status: String, progress: Double = 0.0) = DownloadJobOut(
        id = id, slug = slug, url = "", status = status, progress = progress,
    )

    // ---- CourseCardModel.buildCourseCards ------------------------------------

    @Test
    fun `enrolled course in library is in-progress when partially completed`() {
        val cards = CourseCardModel.buildCourseCards(
            enrolled = listOf(enrolled("a")),
            courses = listOf(summary("a", completed = 3, lessons = 10, progress = 30.0)),
            jobs = emptyList(),
        )
        assertEquals(CourseCardState.IN_PROGRESS, cards.enrolledCards.single().state)
        // stateLabel matches the web badge text
        assertEquals("Downloaded", labelFor(cards.enrolledCards.single()))
    }

    @Test
    fun `enrolled course fully completed maps to completed`() {
        val cards = CourseCardModel.buildCourseCards(
            listOf(enrolled("a")),
            listOf(summary("a", completed = 10, lessons = 10, progress = 100.0)),
            emptyList(),
        )
        assertEquals(CourseCardState.COMPLETED, cards.enrolledCards.single().state)
    }

    @Test
    fun `enrolled course with active job is downloading regardless of other job states`() {
        val cards = CourseCardModel.buildCourseCards(
            listOf(enrolled("a")),
            emptyList(),
            listOf(job(1, "a", "running", progress = 42.0), job(2, "a", "failed")),
        )
        val card = cards.enrolledCards.single()
        assertEquals(CourseCardState.DOWNLOADING, card.state)
        assertEquals(42.0, card.downloadProgress, 0.001)
    }

    @Test
    fun `job states importing completed failed map like the web`() {
        for (pair in listOf(
            "importing" to CourseCardState.PREPARING,
            "completed" to CourseCardState.PREPARING,
            "failed" to CourseCardState.FAILED,
            "cancelled" to CourseCardState.FAILED,
        )) {
            val cards = CourseCardModel.buildCourseCards(
                listOf(enrolled("a")), emptyList(), listOf(job(1, "a", pair.first)),
            )
            assertEquals(pair.first, pair.second, cards.enrolledCards.single().state)
        }
    }

    @Test
    fun `enrolled course without library or job is available to download`() {
        val cards = CourseCardModel.buildCourseCards(listOf(enrolled("a")), emptyList(), emptyList())
        assertEquals(CourseCardState.AVAILABLE, cards.enrolledCards.single().state)
    }

    @Test
    fun `local only cards exclude enrolled courses`() {
        val cards = CourseCardModel.buildCourseCards(
            listOf(enrolled("a")),
            listOf(summary("a", id = 1), summary("b", id = 2)),
            emptyList(),
        )
        assertTrue(cards.enrolledCards.single().localCourseId == 1)
        assertEquals(listOf("b"), cards.localOnlyCards.map { it.slug })
    }

    // ---- ProgramModel ---------------------------------------------------------

    @Test
    fun `local programs come from the server list when reachable`() {
        val server = listOf(
            ProgramOut(
                collectionSlug = "spec",
                title = "The Spec",
                courses = listOf(summary("c1"), summary("c2")),
            ),
        )
        val groups = ProgramModel.localPrograms(server, emptyList())
        assertEquals(1, groups.size)
        assertEquals("The Spec", groups.single().title)
        assertEquals(2, groups.single().courseCount)
    }

    @Test
    fun `offline fallback groups room courses by collection slug`() {
        val room = listOf(
            roomCourse(id = 1, slug = "c1", collectionSlug = "spec", collectionTitle = "The Spec"),
            roomCourse(id = 2, slug = "c2", collectionSlug = "spec", collectionTitle = "The Spec"),
            roomCourse(id = 3, slug = "solo", collectionSlug = "", collectionTitle = ""),
        )
        val groups = ProgramModel.localPrograms(serverPrograms = null, roomCourses = room)
        assertEquals(1, groups.size)
        assertEquals(2, groups.single().courses.size)
        assertEquals("The Spec", groups.single().title)
        // member course slugs drive the "Downloaded courses" standalone filter
        assertEquals(setOf("c1", "c2"), ProgramModel.memberCourseSlugs(groups))
    }

    @Test
    fun `online programs filter and dedupe exactly like the web`() {
        val enrolledPrograms = listOf(
            EnrolledProgramOut(
                slug = "not-enrolled-entry",
                title = "Other Program",
                courseCount = 3,
                courses = listOf(enrolled("zzz")),
            ),
            EnrolledProgramOut(
                slug = "spec-a",
                title = "The Spec",
                courseCount = 5,
                courses = listOf(enrolled("c1")),
            ),
            EnrolledProgramOut(
                slug = "spec-a-dup",
                title = "the spec", // duplicate title (case-insensitive) → dropped
                courseCount = 4,
                courses = listOf(enrolled("c1")),
            ),
        )
        val result = ProgramModel.onlinePrograms(
            enrolledPrograms = enrolledPrograms,
            localProgramSlugs = setOf("spec-a"),
            localProgramTitles = setOf("in library program"),
            enrolledSlugs = setOf("c1"),
        )
        // spec-a is in localProgramSlugs → excluded; "Other Program" entry course not
        // enrolled → excluded. spec-a-dup survives: on the web the slug-excluded
        // spec-a never enters the title-dedupe chain, so "the spec" is not blocked.
        assertEquals(listOf("spec-a-dup"), result.map { it.slug })
    }

    @Test
    fun `online program kept when entry course is enrolled and not local`() {
        val result = ProgramModel.onlinePrograms(
            enrolledPrograms = listOf(
                EnrolledProgramOut(
                    slug = "spec-b",
                    title = "Brand New Spec",
                    courseCount = 4,
                    inLibraryCourses = 1,
                    courses = listOf(enrolled("c1")),
                ),
            ),
            localProgramSlugs = emptySet(),
            localProgramTitles = emptySet(),
            enrolledSlugs = setOf("c1"),
        )
        assertEquals(listOf("spec-b"), result.map { it.slug })
    }

    // ---- helpers --------------------------------------------------------------

    private fun labelFor(card: com.freemind.courseraoffline.ui.courses.CourseCard): String =
        com.freemind.courseraoffline.ui.courses.stateLabel(card.state)

    private fun roomCourse(id: Int, slug: String, collectionSlug: String, collectionTitle: String) =
        CourseEntity(
            id = id, slug = slug, title = slug, description = "", kind = "course",
            collectionSlug = collectionSlug, collectionTitle = collectionTitle,
            artworkUrl = null, artworkFile = null, moduleCount = 1, lessonCount = 10,
            completedCount = 0, progressPercent = 0.0, lastLessonId = null,
            lastAccessed = null, updatedAt = 0L,
        )
}
