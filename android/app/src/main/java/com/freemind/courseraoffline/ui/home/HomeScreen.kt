package com.freemind.courseraoffline.ui.home

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.freemind.courseraoffline.AppContainer
import com.freemind.courseraoffline.data.db.LessonEntity
import com.freemind.courseraoffline.ui.formatPercent

/** Offline-first Home: cached content renders instantly without any server call. */
@Composable
fun HomeScreen(container: AppContainer, onOpenCourse: (Int) -> Unit) {
    val courses by container.db.courseDao().coursesFlow().collectAsState(initial = emptyList())
    val continueWatching by container.db.courseDao().continueWatchingFlow().collectAsState(initial = emptyList())
    val pendingCount by container.db.pendingProgressDao().countFlow().collectAsState(initial = 0)
    val downloads by container.downloadQueue.downloadsFlow().collectAsState(initial = emptyList())

    LazyColumn(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item { Text("Home", style = MaterialTheme.typography.headlineMedium) }
        item {
            val active = downloads.count { it.state == "QUEUED" || it.state == "RUNNING" }
            Text(
                when {
                    active > 0 -> "Syncing: $active file(s) in progress"
                    pendingCount > 0 -> "Offline: $pendingCount progress change(s) waiting to sync"
                    else -> "Offline library: ${courses.size} course(s) cached"
                },
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        if (continueWatching.isNotEmpty()) {
            item { Text("Continue Watching", style = MaterialTheme.typography.titleMedium) }
            items(continueWatching, key = { it.lessonId }) { lesson ->
                ContinueRow(lesson, onOpenCourse)
            }
        }

        item { Text("Offline Courses", style = MaterialTheme.typography.titleMedium) }
        if (courses.isEmpty()) {
            item {
                Text(
                    "Nothing downloaded yet. Open Courses to browse the NAS catalog " +
                        "(available when connected to your home network).",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        } else {
            items(courses, key = { it.id }) { course ->
                Card(
                    modifier = Modifier.fillMaxWidth().clickable { onOpenCourse(course.id) },
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                ) {
                    Column(Modifier.padding(14.dp)) {
                        Text(course.title, style = MaterialTheme.typography.titleSmall)
                        Text(
                            "${course.completedCount}/${course.lessonCount} lessons · ${formatPercent(course.progressPercent)}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        LinearProgressIndicator(
                            progress = { course.progressPercent.toFloat() / 100f },
                            modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ContinueRow(lesson: LessonEntity, onOpenCourse: (Int) -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth().clickable { onOpenCourse(lesson.courseId) },
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Row(Modifier.padding(14.dp)) {
            Column(Modifier.weight(1f)) {
                Text(lesson.title, style = MaterialTheme.typography.titleSmall, maxLines = 1)
                Text(lesson.moduleTitle, style = MaterialTheme.typography.bodySmall, maxLines = 1, color = MaterialTheme.colorScheme.onSurfaceVariant)
                LinearProgressIndicator(
                    progress = {
                        if (lesson.duration != null && lesson.duration > 0)
                            (lesson.localPositionSeconds / lesson.duration!!).toFloat().coerceIn(0f, 1f) else 0f
                    },
                    modifier = Modifier.fillMaxWidth().padding(top = 6.dp),
                )
            }
        }
    }
}
