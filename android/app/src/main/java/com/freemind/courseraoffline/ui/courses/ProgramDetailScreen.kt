package com.freemind.courseraoffline.ui.courses

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.freemind.courseraoffline.AppContainer
import com.freemind.courseraoffline.data.api.ProgramOut
import com.freemind.courseraoffline.ui.ErrorBanner
import com.freemind.courseraoffline.ui.formatPercent
import kotlinx.coroutines.launch

/**
 * Program detail (web: /programs/{slug}): the specialization/certificate header
 * with its learning progress, the member courses as cards, and the phone-side
 * action the web cannot do: queue the whole program for offline sync in one tap.
 */
@Composable
fun ProgramDetailScreen(
    container: AppContainer,
    collectionSlug: String,
    onBack: () -> Unit,
    onOpenCourse: (Int) -> Unit,
) {
    val scope = rememberCoroutineScope()
    val cached by container.db.courseDao().coursesFlow().collectAsState(initial = emptyList())

    var program by remember { mutableStateOf<ProgramOut?>(null) }
    var loading by remember { mutableStateOf(true) }
    var serverError by remember { mutableStateOf("") }
    var syncing by remember { mutableStateOf(false) }
    var syncMessage by remember { mutableStateOf("") }
    var videoOnly by remember { mutableStateOf(true) }

    LaunchedEffect(collectionSlug) {
        videoOnly = container.settings.current().videoOnlyDefault
        try {
            program = container.api().programs().programs.firstOrNull { it.collectionSlug == collectionSlug }
        } catch (_: Exception) {
            // Offline: fall back to the cached grouping below.
        }
        loading = false
    }

    val group = program?.let {
        ProgramGroup(
            collectionSlug = it.collectionSlug,
            title = it.title,
            courses = it.courses,
        )
    } ?: ProgramModel.localPrograms(null, cached).firstOrNull { it.collectionSlug == collectionSlug }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        if (loading) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            return@Column
        }
        if (group == null) {
            Text("Program not found in your library.", style = MaterialTheme.typography.bodyMedium)
            TextButton(onClick = onBack) { Text("Back") }
            return@Column
        }

        Text(group.title, style = MaterialTheme.typography.headlineSmall)
        Text(
            "Specialization · ${group.courseCount} courses · ${group.lessonCount} lessons",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(
            "Learning Progress: ${formatPercent(group.progressPercent)}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 4.dp),
        )
        LinearProgressIndicator(
            progress = { group.progressPercent.toFloat() / 100f },
            modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
        )
        ErrorBanner(serverError)

        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(vertical = 4.dp)) {
            Checkbox(checked = videoOnly, onCheckedChange = { videoOnly = it })
            Text(
                "Videos only (uncheck to include subtitles, readings and narration)",
                style = MaterialTheme.typography.bodySmall,
            )
        }

        Button(
            enabled = !syncing && group.courses.isNotEmpty(),
            onClick = {
                syncing = true
                syncMessage = ""
                scope.launch {
                    try {
                        val count = container.repository().enqueueWholeCourses(
                            courseIds = group.courses.map { it.id },
                            videoOnly = videoOnly,
                            queue = container.downloadQueue,
                        )
                        container.startSync()
                        syncMessage = "Queued $count file(s) — see the Downloads tab."
                    } catch (e: Exception) {
                        serverError = "Sync failed: ${e.message ?: "check server URL and network"}"
                    } finally {
                        syncing = false
                    }
                }
            },
            modifier = Modifier.padding(vertical = 8.dp),
        ) {
            Text(if (syncing) "Queuing…" else "Sync all ${group.courseCount} courses to phone")
        }
        if (syncMessage.isNotBlank()) {
            Text(
                syncMessage,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.primary,
            )
        }

        Text("Courses", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 8.dp))
        val cards = CourseCardModel.buildCourseCards(
            enrolled = emptyList(),
            courses = group.courses,
            jobs = emptyList(),
        ).localOnlyCards
        LazyVerticalGrid(
            columns = GridCells.Fixed(2),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            modifier = Modifier.fillMaxSize().padding(vertical = 8.dp),
        ) {
            items(cards, key = { "pc-${it.slug}" }) { card ->
                CourseCardView(
                    container = container,
                    card = card,
                    onOpen = { card.localCourseId?.let(onOpenCourse) },
                    onDownload = {},
                    onCancel = {},
                    onRetry = {},
                    onOpenDownloads = {},
                )
            }
        }
    }
}
