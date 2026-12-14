package com.freemind.courseraoffline.download

import com.freemind.courseraoffline.data.db.ResourceEntity

/**
 * Pure selection logic — testable without Android. The server does not expose file
 * sizes, so byte estimates are marked incomplete (see android/docs/API-CONTRACT.md).
 */
data class EstimatedSelection(
    val resources: List<ResourceEntity>,
    val fileCount: Int,
    /** null when the server metadata does not carry sizes. */
    val estimatedBytes: Long?,
) {
    val sizeEstimateKnown: Boolean get() = estimatedBytes != null
}

object SelectionEstimator {
    /**
     * Pick downloadable resources for the selected lessons.
     * @param videoOnly true → download videos only; false → videos, subtitles, readings
     * (as audio narration "audio" kind too) and transcripts are included when present.
     */
    fun select(
        resourcesByLesson: Map<Int, List<ResourceEntity>>,
        selectedLessonIds: Set<Int>,
        videoOnly: Boolean,
    ): EstimatedSelection {
        val wantedKinds = if (videoOnly) setOf("video") else setOf("video", "subtitle", "reading", "audio")
        val chosen = mutableListOf<ResourceEntity>()
        for (lessonId in selectedLessonIds.sorted()) {
            val items = resourcesByLesson[lessonId].orEmpty()
            chosen += items.filter { it.kind in wantedKinds && it.available }
        }
        return EstimatedSelection(
            resources = chosen,
            fileCount = chosen.size,
            // ResourceOut carries no size; Content-Length is only known during download.
            estimatedBytes = null,
        )
    }
}
