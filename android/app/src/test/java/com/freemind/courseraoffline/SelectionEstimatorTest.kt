package com.freemind.courseraoffline

import com.freemind.courseraoffline.data.db.ResourceEntity
import com.freemind.courseraoffline.download.SelectionEstimator
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SelectionEstimatorTest {

    private fun resource(id: Int, lessonId: Int, kind: String, available: Boolean = true) =
        ResourceEntity(
            resourceId = id, lessonId = lessonId, courseId = 1, kind = kind, name = "r$id",
            language = "en", mime = "video/mp4", available = available,
            remotePath = "/api/library/resources/$id/file",
        )

    private val catalog = mapOf(
        101 to listOf(
            resource(1, 101, "video"),
            resource(2, 101, "subtitle"),
            resource(3, 101, "reading"),
            resource(9, 101, "reading", available = false),
        ),
        102 to listOf(resource(4, 102, "video")),
        103 to listOf(resource(5, 103, "audio")),
    )

    @Test
    fun `video only selection picks only available videos`() {
        val result = SelectionEstimator.select(catalog, setOf(101, 102), videoOnly = true)
        assertEquals(listOf(1, 4), result.resources.map { it.resourceId })
        assertEquals(2, result.fileCount)
    }

    @Test
    fun `full selection includes subtitles readings and narration`() {
        val result = SelectionEstimator.select(catalog, setOf(101, 103), videoOnly = false)
        assertEquals(listOf(1, 2, 3, 5), result.resources.map { it.resourceId })
    }

    @Test
    fun `unavailable resources are never selected`() {
        val result = SelectionEstimator.select(catalog, setOf(101), videoOnly = false)
        assertFalse(result.resources.any { !it.available })
    }

    @Test
    fun `unselected lessons contribute nothing`() {
        val result = SelectionEstimator.select(catalog, setOf(102), videoOnly = false)
        assertEquals(listOf(4), result.resources.map { it.resourceId })
    }

    @Test
    fun `byte estimate is incomplete because the API exposes no sizes`() {
        val result = SelectionEstimator.select(catalog, setOf(101), videoOnly = true)
        assertNull(result.estimatedBytes)
        assertFalse(result.sizeEstimateKnown)
    }

    @Test
    fun `empty selection yields empty result`() {
        val result = SelectionEstimator.select(catalog, emptySet(), videoOnly = false)
        assertTrue(result.resources.isEmpty())
        assertEquals(0, result.fileCount)
    }
}
