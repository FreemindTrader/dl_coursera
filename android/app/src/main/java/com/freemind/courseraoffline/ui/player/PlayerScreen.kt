package com.freemind.courseraoffline.ui.player

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import com.freemind.courseraoffline.AppContainer
import com.freemind.courseraoffline.data.db.LessonEntity
import com.freemind.courseraoffline.data.db.ResourceEntity
import com.freemind.courseraoffline.data.db.ResourceState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.File

/**
 * Media3 ExoPlayer playback. Source priority (android/docs/API-CONTRACT.md):
 *  1. verified local file  2. NAS stream when reachable  3. "Not downloaded" state.
 * Progress is saved locally every 5 s while playing and queued for NAS sync.
 */
@Composable
fun PlayerScreen(container: AppContainer, lessonId: Int, onBack: () -> Unit) {
    val context = LocalContext.current
    val lessonEntity = produceState<LessonEntity?>(initialValue = null, lessonId) {
        value = container.db.courseDao().lesson(lessonId)
    }.value

    if (lessonEntity == null) {
        Placeholder("Lesson not found in the offline library.", onBack)
        return
    }

    val resources by container.db.courseDao().resourcesForLessonFlow(lessonId)
        .collectAsState(initial = emptyList())
    val video = resources.firstOrNull { it.kind == "video" && it.state == ResourceState.DONE && it.localPath != null }
    // Prefer the server-converted VTT companion (synthetic negative id, .vtt on disk)
    // over raw "subtitle" resources that may be plain SubRip files.
    val subtitle = resources
        .filter { it.kind == "subtitle" && it.state == ResourceState.DONE && it.localPath != null }
        .sortedWith(
            compareByDescending<ResourceEntity> { it.resourceId < 0 }
                .thenByDescending { it.localPath?.endsWith(".vtt", ignoreCase = true) == true }
        )
        .firstOrNull()

    if (video == null) {
        Placeholder("Not downloaded. Connect to your NAS and sync this lesson from the course page.", onBack)
        return
    }

    val player = remember(video.localPath, subtitle?.localPath) {
        ExoPlayer.Builder(context).build().apply {
            val builder = MediaItem.Builder()
                .setUri(File(video.localPath!!).toURI().toString())
            if (subtitle?.localPath != null) {
                val file = File(subtitle.localPath!!)
                val isSrt = file.extension.equals("srt", ignoreCase = true)
                builder.setSubtitleConfigurations(
                    listOf(
                        MediaItem.SubtitleConfiguration.Builder(android.net.Uri.fromFile(file))
                            .setMimeType(if (isSrt) MimeTypes.APPLICATION_SUBRIP else MimeTypes.TEXT_VTT)
                            .setLanguage(subtitle.language.ifBlank { "en" })
                            .setSelectionFlags(C.SELECTION_FLAG_DEFAULT)
                            .build()
                    )
                )
            }
            setMediaItem(builder.build())
            seekTo((lessonEntity.localPositionSeconds * 1000).toLong())
            playWhenReady = true
            prepare()
        }
    }

    LaunchedEffect(player, lessonEntity) {
        var lastSaved = -1.0
        while (true) {
            delay(5000)
            val position = player.currentPosition / 1000.0
            val duration = player.duration.takeIf { it > 0 }?.let { it / 1000.0 }
                ?: lessonEntity.duration
            val completed = duration?.let { position >= it * 0.95 } ?: false
            if (kotlin.math.abs(position - lastSaved) > 5 || completed) {
                lastSaved = position
                container.progressSyncer().recordChange(lessonEntity, completed, position)
            }
        }
    }

    DisposableEffect(player) {
        onDispose {
            // Final local save on exit; sync happens on reconnect.
            val position = player.currentPosition / 1000.0
            val duration = player.duration.takeIf { it > 0 }?.let { it / 1000.0 }
                ?: lessonEntity.duration
            val completed = duration?.let { position >= it * 0.95 } ?: false
            val entity = lessonEntity
            CoroutineScope(Dispatchers.IO).launch {
                container.progressSyncer().recordChange(entity, completed, position)
            }
            player.release()
        }
    }

    Column(Modifier.fillMaxSize().background(Color.Black)) {
        Box(Modifier.fillMaxWidth().weight(1f)) {
            AndroidView(
                factory = { ctx -> PlayerView(ctx).apply { this.player = player; useController = true } },
                modifier = Modifier.fillMaxSize(),
            )
        }
        Row(Modifier.fillMaxWidth().padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(
                lessonEntity.title,
                color = Color.White,
                style = MaterialTheme.typography.titleSmall,
                maxLines = 1,
                modifier = Modifier.weight(1f).padding(end = 8.dp),
            )
            TextButton(onClick = onBack) { Text("Done", color = Color.White) }
        }
    }
}

@Composable
private fun Placeholder(message: String, onBack: () -> Unit) {
    Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Playback", style = MaterialTheme.typography.titleMedium)
        Text(message, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        TextButton(onClick = onBack) { Text("Back") }
    }
}
