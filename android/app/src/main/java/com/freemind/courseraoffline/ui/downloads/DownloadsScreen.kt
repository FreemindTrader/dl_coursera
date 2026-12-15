package com.freemind.courseraoffline.ui.downloads

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import com.freemind.courseraoffline.data.db.ResourceState
import com.freemind.courseraoffline.ui.ErrorBanner
import kotlinx.coroutines.launch

@Composable
fun DownloadsScreen(container: AppContainer) {
    val scope = rememberCoroutineScope()
    val downloads by container.downloadQueue.downloadsFlow().collectAsState(initial = emptyList())
    val downloaded by container.downloadQueue.downloadedFlow().collectAsState(initial = emptyList())
    var error by remember { mutableStateOf("") }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Text("Downloads", style = MaterialTheme.typography.headlineMedium)
        val usageMb = container.files.usageBytes() / (1024 * 1024)
        val freeGb = container.downloadQueue.freeStorageBytes() / (1024L * 1024 * 1024)
        Text(
            "Storage: ${usageMb} MB used · ${freeGb} GB free on device",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        ErrorBanner(error)

        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            val queue = downloads.filter { it.state in setOf(ResourceState.QUEUED, ResourceState.RUNNING) }
            val failed = downloads.filter { it.state == ResourceState.FAILED }

            if (queue.isNotEmpty()) {
                item { Text("Active queue", style = MaterialTheme.typography.titleMedium) }
                items(queue, key = { it.resourceId }) { resource ->
                    Column(Modifier.fillMaxWidth()) {
                        Text("${resource.kind}: ${resource.name.ifBlank { resource.remotePath }}", maxLines = 1)
                        val progress = if (resource.bytesTotal > 0) {
                            resource.bytesDownloaded.toFloat() / resource.bytesTotal
                        } else 0f
                        LinearProgressIndicator(progress = { progress }, modifier = Modifier.fillMaxWidth())
                        Row {
                        Text(
                            if (resource.bytesTotal > 0) {
                                "${resource.bytesDownloaded / 1024} / ${resource.bytesTotal / 1024} KB"
                            } else if (resource.state == ResourceState.QUEUED) "queued…" else "starting…",
                                style = MaterialTheme.typography.bodySmall,
                                modifier = Modifier.weight(1f),
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            TextButton(onClick = {
                                scope.launch {
                                    try {
                                        container.downloadQueue.cancel(resource.resourceId)
                                    } catch (e: Exception) {
                                        error = e.message ?: "cancel failed"
                                    }
                                }
                            }) { Text("Cancel") }
                        }
                    }
                }
            }

            if (failed.isNotEmpty()) {
                item { Text("Failed", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.error) }
                items(failed, key = { it.resourceId }) { resource ->
                    Column(Modifier.fillMaxWidth()) {
                        Text(resource.name.ifBlank { resource.remotePath }, maxLines = 1)
                        Text(
                            resource.error ?: "failed",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.error,
                        )
                        Row {
                            TextButton(onClick = {
                                scope.launch { container.downloadQueue.requeue(listOf(resource)) ; container.startSync() }
                            }) { Text("Retry") }
                            TextButton(onClick = { scope.launch { container.downloadQueue.cancel(resource.resourceId) } }) {
                                Text("Remove")
                            }
                        }
                    }
                }
            }

            item { Text("Completed", style = MaterialTheme.typography.titleMedium) }
            if (downloaded.isEmpty()) {
                item {
                    Text(
                        "No completed downloads yet.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            items(downloaded, key = { it.resourceId }) { resource ->
                Column(Modifier.fillMaxWidth()) {
                    Text("${resource.kind}: ${resource.name.ifBlank { "lesson ${resource.lessonId}" }}", maxLines = 1)
                    Row {
                        Text(
                            formatBytes(resource.bytesTotal),
                            style = MaterialTheme.typography.bodySmall,
                            modifier = Modifier.weight(1f),
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        TextButton(onClick = {
                            scope.launch { container.downloadQueue.deleteDownloaded(resource.resourceId) }
                        }) { Text("Delete") }
                    }
                }
            }
        }
    }
}

private fun formatBytes(bytes: Long): String = when {
    bytes >= 1024L * 1024 * 1024 -> "${bytes / (1024L * 1024 * 1024)} GB"
    bytes >= 1024L * 1024 -> "${bytes / (1024L * 1024)} MB"
    bytes > 0 -> "${bytes / 1024} KB"
    else -> "—"
}
