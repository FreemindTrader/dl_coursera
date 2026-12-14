package com.freemind.courseraoffline.ui

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.freemind.courseraoffline.AppContainer
import com.freemind.courseraoffline.data.db.CourseEntity
import kotlinx.coroutines.launch

/** Shared helpers. */
fun formatPercent(value: Double): String = "${value.toInt()}%"

@Composable
fun ErrorBanner(message: String) {
    if (message.isNotEmpty()) {
        Text(
            message,
            color = MaterialTheme.colorScheme.error,
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.padding(vertical = 4.dp),
        )
    }
}

/** Courses tab: browse the NAS catalog when connected, cached courses otherwise. */
@Composable
fun CoursesScreen(container: AppContainer, onOpenCourse: (Int) -> Unit) {
    val scope = rememberCoroutineScope()
    val cached by container.db.courseDao().coursesFlow().collectAsState(initial = emptyList())
    var serverError by remember { mutableStateOf("") }
    var refreshing by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Row {
            Text(
                "Courses",
                style = MaterialTheme.typography.headlineMedium,
                modifier = Modifier.weight(1f),
            )
        }
        Text(
            "${cached.size} course(s) cached locally",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        ErrorBanner(serverError)
        CardButton(
            label = if (refreshing) "Refreshing…" else "Refresh catalog from NAS",
            enabled = !refreshing,
        ) {
            refreshing = true
            serverError = ""
            scope.launch {
                refreshing = false
                try {
                    val updated = container.repository().refreshCatalog()
                    serverError = if (updated == 0) "Could not reach the NAS. Showing cached courses." else ""
                } catch (e: Exception) {
                    serverError = "Connection failed: ${e.message ?: "check server URL and network"}"
                }
            }
        }
        LazyColumn(verticalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(10.dp)) {
            items(cached, key = { it.id }) { course ->
                CourseRow(course, onOpenCourse)
            }
        }
    }
}

@Composable
private fun CourseRow(course: CourseEntity, onOpenCourse: (Int) -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth().clickable { onOpenCourse(course.id) },
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Column(Modifier.padding(14.dp)) {
            Text(course.title, style = MaterialTheme.typography.titleSmall)
            if (course.collectionTitle.isNotBlank()) {
                Text(
                    course.collectionTitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Text(
                "${course.moduleCount} modules · ${course.lessonCount} lessons · ${formatPercent(course.progressPercent)}",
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
