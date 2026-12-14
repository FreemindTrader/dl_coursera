package com.freemind.courseraoffline.ui.courses

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.freemind.courseraoffline.AppContainer
import com.freemind.courseraoffline.data.db.LessonEntity
import com.freemind.courseraoffline.data.db.ResourceState
import com.freemind.courseraoffline.download.SelectionEstimator
import com.freemind.courseraoffline.download.SyncWorker
import com.freemind.courseraoffline.ui.ErrorBanner
import com.freemind.courseraoffline.ui.formatPercent
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch

/**
 * Course detail: module/lesson hierarchy with per-lesson selection for phone sync.
 * Selection is explicit — nothing downloads unless the user taps "Sync Selected".
 */
@Composable
fun CourseDetailScreen(
    container: AppContainer,
    courseId: Int,
    onBack: () -> Unit,
    onPlayLesson: (Int) -> Unit,
    onOpenReading: (Int) -> Unit,
) {
    val scope = rememberCoroutineScope()
    val lessons by container.db.courseDao().lessonsFlow(courseId).collectAsState(initial = emptyList())
    val allResources = remember { mutableStateMapOf<Int, List<com.freemind.courseraoffline.data.db.ResourceEntity>>() }
    var course by remember { mutableStateOf<com.freemind.courseraoffline.data.db.CourseEntity?>(null) }
    var selected by remember { mutableStateOf(setOf<Int>()) }
    var videoOnly by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf("") }
    var syncing by remember { mutableStateOf(false) }

    LaunchedEffect(courseId) {
        course = container.db.courseDao().course(courseId)
        error = if (!container.repository().refreshCourse(courseId)) {
            // Offline: the cached rows below are still fully usable.
            ""
        } else {
            course = container.db.courseDao().course(courseId)
            ""
        }
        for (lesson in container.db.courseDao().lessonsForCourse(courseId)) {
            allResources[lesson.lessonId] = container.db.courseDao().resourcesForLesson(lesson.lessonId)
        }
    }

    val settings = container.settings
    LaunchedEffect(Unit) { videoOnly = settings.current().videoOnlyDefault }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Text(course?.title ?: "Course", style = MaterialTheme.typography.headlineSmall)
        course?.let {
            Text(
                "${it.completedCount}/${it.lessonCount} lessons · ${formatPercent(it.progressPercent)}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        ErrorBanner(error)

        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(vertical = 4.dp)) {
            Checkbox(checked = videoOnly, onCheckedChange = { videoOnly = it })
            Text("Videos only (uncheck to include subtitles, readings and narration)")
        }

        val estimate = SelectionEstimator.select(allResources.toMap(), selected, videoOnly)
        Text(
            "Selected: ${estimate.fileCount} file(s)" +
                if (!estimate.sizeEstimateKnown && estimate.fileCount > 0) {
                    " · size estimate unavailable (NAS does not expose file sizes)"
                } else "",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )

        Button(
            enabled = selected.isNotEmpty() && !syncing,
            onClick = {
                syncing = true
                error = ""
                scope.launch {
                    try {
                        val chosen = SelectionEstimator.select(allResources.toMap(), selected, videoOnly)
                        container.downloadQueue.enqueue(chosen.resources)
                        container.startSync()
                    } catch (e: Exception) {
                        error = e.message ?: "sync failed"
                    } finally {
                        syncing = false
                    }
                }
            },
            modifier = Modifier.padding(vertical = 8.dp),
        ) {
            Text(if (syncing) "Queuing…" else "Sync Selected to Phone")
        }

        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            val grouped = lessons.groupBy { it.moduleTitle }
            for ((moduleTitle, moduleLessons) in grouped) {
                item(key = "m-$moduleTitle") {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.fillMaxWidth().clickable {
                            val ids = moduleLessons.map { it.lessonId }.toSet()
                            selected = if (selected.containsAll(ids)) selected - ids else selected + ids
                        },
                    ) {
                        Checkbox(checked = selected.containsAll(moduleLessons.map { it.lessonId }), onCheckedChange = null)
                        Text(
                            moduleTitle,
                            style = MaterialTheme.typography.titleMedium,
                            modifier = Modifier.weight(1f),
                        )
                        Text(
                            "(${moduleLessons.size} lessons)",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
                items(moduleLessons, key = { it.lessonId }) { lesson ->
                    LessonRow(
                        container = container,
                        lesson = lesson,
                        selected = lesson.lessonId in selected,
                        onSelect = {
                            selected = if (lesson.lessonId in selected) selected - lesson.lessonId
                            else selected + lesson.lessonId
                        },
                        onPlay = { onPlayLesson(lesson.lessonId) },
                        onReading = { onOpenReading(lesson.lessonId) },
                    )
                }
            }
        }
    }
}

@Composable
private fun LessonRow(
    container: AppContainer,
    lesson: LessonEntity,
    selected: Boolean,
    onSelect: () -> Unit,
    onPlay: () -> Unit,
    onReading: () -> Unit,
) {
    val scope = rememberCoroutineScope()
    val resources by container.db.courseDao().resourcesForLessonFlow(lesson.lessonId)
        .collectAsState(initial = emptyList())
    val hasVideo = resources.any { it.kind == "video" && it.state == ResourceState.DONE }
    val downloading = resources.any { it.state == ResourceState.QUEUED || it.state == ResourceState.RUNNING }

    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Checkbox(checked = selected, onCheckedChange = { onSelect() })
        Column(Modifier.weight(1f).clickable {
            if (hasVideo) onPlay() else onReading()
        }) {
            Text(lesson.title, style = MaterialTheme.typography.bodyMedium, maxLines = 2)
            Text(
                buildString {
                    append(lesson.lessonType)
                    lesson.duration?.let { append(" · ${it.toInt() / 60} min") }
                    when {
                        hasVideo -> append(" · downloaded")
                        downloading -> append(" · downloading…")
                    }
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        if (lesson.hasSubtitles) {
            Text("CC", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.secondary)
        }
        androidx.compose.material3.TextButton(onClick = onReading) { Text("Read") }
        androidx.compose.material3.TextButton(
            enabled = hasVideo,
            onClick = onPlay,
        ) { Text(if (hasVideo) "Play" else "Offline") }
    }
}
