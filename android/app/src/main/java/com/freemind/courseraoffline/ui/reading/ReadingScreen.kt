package com.freemind.courseraoffline.ui.reading

import android.webkit.WebView
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.produceState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.freemind.courseraoffline.AppContainer
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import java.io.File

/**
 * Offline reading view. The document is cached from `/api/library/lessons/{id}/reading`
 * together with its referenced image/style assets; asset references are rewritten to
 * local `file://` paths. The WebView blocks JavaScript and arbitrary file access.
 */
@Composable
fun ReadingScreen(container: AppContainer, lessonId: Int, onBack: () -> Unit) {
    val state = produceState<ReadingState>(initialValue = ReadingState.Loading, lessonId) {
        value = withContext(Dispatchers.IO) { loadOrCacheReading(container, lessonId) }
    }

    when (val s = state.value) {
        is ReadingState.Ready -> {
            var webView by remember { mutableStateOf<WebView?>(null) }
            Column(Modifier.fillMaxSize()) {
                TextButton(onClick = onBack) { Text("Back") }
            AndroidView(
                modifier = Modifier.fillMaxSize(),
                factory = { ctx ->
                    WebView(ctx).apply {
                        settings.javaScriptEnabled = false // CSP-equivalent: no untrusted JS
                        settings.allowFileAccessFromFileURLs = false
                        settings.allowUniversalAccessFromFileURLs = false
                        settings.allowContentAccess = false
                    }.also { webView = it }
                },
                    update = { view ->
                        view.loadDataWithBaseURL(
                            "file:///android_res/",
                            s.html,
                            "text/html",
                            "utf-8",
                            null,
                        )
                    },
                )
            }
        }
        is ReadingState.Unavailable -> {
            Column(Modifier.fillMaxSize().padding(24.dp)) {
                Text("Reading", style = MaterialTheme.typography.titleMedium)
                Text(
                    s.message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                TextButton(onClick = onBack) { Text("Back") }
            }
        }
        ReadingState.Loading -> Unit
    }
}

sealed interface ReadingState {
    data object Loading : ReadingState
    data class Ready(val html: String) : ReadingState
    data class Unavailable(val message: String) : ReadingState
}

/** Cached-when-online: reuse the stored reading if present, else fetch and rewrite. */
internal suspend fun loadOrCacheReading(container: AppContainer, lessonId: Int): ReadingState =
    withContext(Dispatchers.IO) {
        val dao = container.db.courseDao()
        val lesson = dao.lesson(lessonId)
            ?: return@withContext ReadingState.Unavailable("Lesson not cached on this phone.")
        val courseId = lesson.courseId
        val file = container.files.readingFile(courseId, lessonId)
        if (file.isFile) {
            return@withContext ReadingState.Ready(file.readText(Charsets.UTF_8))
        }
        val settings = try {
            container.settings.current()
        } catch (_: Exception) {
            null
        } ?: return@withContext ReadingState.Unavailable("No server configured.")
        try {
            val client = container.authedClient
            val response = client.newCall(
                okhttp3.Request.Builder()
                    .url(settings.serverUrl.trimEnd('/') + "/api/library/lessons/$lessonId/reading")
                    .build()
            ).execute()
            response.use { resp ->
                if (!resp.isSuccessful) {
                    return@withContext ReadingState.Unavailable(
                        if (resp.code == 404) "This lesson has no reading content." else "Server error ${resp.code}."
                    )
                }
                val html = resp.body!!.string()
                val rewritten = rewriteAndCacheAssets(
                    html = html,
                    courseId = courseId,
                    lessonId = lessonId,
                    assetsDir = container.files.assetsDir(courseId, lessonId),
                    serverUrl = settings.serverUrl,
                    client = client,
                )
                container.files.readingFile(courseId, lessonId).writeText(rewritten, Charsets.UTF_8)
                ReadingState.Ready(rewritten)
            }
        } catch (e: Exception) {
            ReadingState.Unavailable("Offline: this reading has not been downloaded yet.")
        }
    }

/** Rewrite /api/library/courses/{id}/asset/... references to local files, caching each asset. */
internal fun rewriteAndCacheAssets(
    html: String,
    courseId: Int,
    lessonId: Int,
    assetsDir: File,
    serverUrl: String,
    client: OkHttpClient,
): String {
    assetsDir.mkdirs()
    val attributePattern = Regex("""(src|href)\s*=\s*(["'])([^"']*(?:%2F|/))?(api/library/courses/\d+/asset/[^"']*)\2""")
    return attributePattern.replace(html) { match ->
        val attribute = match.groupValues[1]
        val quote = match.groupValues[2]
        val relative = match.groupValues[4]
        val decoded = java.net.URLDecoder.decode(relative, "UTF-8")
        val assetPath = decoded.removePrefix("api/library/courses/$courseId/asset/")
        val target = File(assetsDir, assetPath.replace('/', '_'))
        try {
            if (!target.isFile || target.length() == 0L) {
                val url = serverUrl.trimEnd('/') + "/api/library/courses/$courseId/asset/" + assetPath
                client.newCall(okhttp3.Request.Builder().url(url).build()).execute().use { resp ->
                    if (resp.isSuccessful) {
                        target.parentFile?.mkdirs()
                        target.writeBytes(resp.body!!.bytes())
                    }
                }
            }
            if (target.isFile) {
                "$attribute=$quote${target.toURI()}$quote"
            } else {
                match.value // asset unavailable: keep original reference
            }
        } catch (_: Exception) {
            match.value
        }
    }
}
