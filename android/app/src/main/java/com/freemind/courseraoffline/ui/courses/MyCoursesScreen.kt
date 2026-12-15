package com.freemind.courseraoffline.ui.courses

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.freemind.courseraoffline.AppContainer
import com.freemind.courseraoffline.data.api.AuthStatusOut
import com.freemind.courseraoffline.data.api.DownloadJobOut
import com.freemind.courseraoffline.data.api.EnrolledOut
import com.freemind.courseraoffline.data.api.ProgramOut
import com.freemind.courseraoffline.data.api.SettingsOut
import com.freemind.courseraoffline.data.db.CourseEntity
import com.freemind.courseraoffline.ui.ErrorBanner
import com.freemind.courseraoffline.ui.formatPercent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Android port of the web MyCoursesPage (offline_platform/frontend/src/pages/
 * MyCoursesPage.tsx): identical sections ("Specializations & Certificates",
 * "Enrolled courses", "Downloaded courses"), identical card states and actions,
 * laid out as a 2-column grid because of the smaller phone screen.
 */
@Composable
fun MyCoursesScreen(
    container: AppContainer,
    onOpenCourse: (Int) -> Unit,
    onOpenProgram: (String) -> Unit,
    onOpenDownloads: () -> Unit,
) {
    val scope = rememberCoroutineScope()
    val cached by container.db.courseDao().coursesFlow().collectAsState(initial = emptyList())

    var query by remember { mutableStateOf("") }
    var online by remember { mutableStateOf(false) }
    var loading by remember { mutableStateOf(true) }
    var serverError by remember { mutableStateOf("") }
    var refreshing by remember { mutableStateOf(false) }
    var pending by remember { mutableStateOf(false) } // NAS download request in flight

    var programs by remember { mutableStateOf<List<ProgramOut>?>(null) }
    var enrolled by remember { mutableStateOf<EnrolledOut?>(null) }
    var auth by remember { mutableStateOf<AuthStatusOut?>(null) }
    var settings by remember { mutableStateOf<SettingsOut?>(null) }
    var jobs by remember { mutableStateOf<List<DownloadJobOut>>(emptyList()) }

    suspend fun refreshSnapshot(refreshEnrolled: Boolean) {
        try {
            val api = container.api()
            val newSettings = api.settings()
            settings = newSettings
            programs = api.programs().programs
            auth = api.authStatus(validate = 0)
            enrolled = api.enrolled(refresh = if (refreshEnrolled) 1 else 0)
            jobs = api.downloads()
            online = true
            serverError = ""
        } catch (e: Exception) {
            online = false
            serverError = "Could not reach the NAS — showing your downloaded library only."
        }
    }

    LaunchedEffect(Unit) {
        refreshSnapshot(refreshEnrolled = false)
        loading = false
        // Same 4 s job polling cadence as the web dashboard (NAS download progress).
        while (isActive) {
            delay(4000)
            if (online) {
                try {
                    jobs = container.api().downloads()
                } catch (_: Exception) {
                    // transient poll failure: keep the last snapshot
                }
            }
        }
    }

    val downloadOptions = settings?.let {
        com.freemind.courseraoffline.data.api.DownloadOptionsIn(
            quizzes = it.downloadQuizzes == "true",
            readingAudio = it.downloadReadingAudio == "true",
            subtitles = it.subtitleLanguages.ifBlank { "en" },
        )
    } ?: com.freemind.courseraoffline.data.api.DownloadOptionsIn()

    fun startDownload(slug: String, program: Boolean) {
        scope.launch {
            pending = true
            try {
                val url = if (program) "https://www.coursera.org/specializations/$slug"
                else "https://www.coursera.org/learn/$slug"
                container.api().createDownload(
                    com.freemind.courseraoffline.data.api.DownloadCreateIn(url, downloadOptions)
                )
            } catch (e: Exception) {
                serverError = "Download request failed: ${e.message ?: "check server URL and network"}"
            } finally {
                pending = false
                refreshSnapshot(refreshEnrolled = false)
            }
        }
    }

    fun cancelJob(jobId: Int) {
        scope.launch {
            try {
                container.api().cancelDownload(jobId)
            } catch (_: Exception) {
            }
            refreshSnapshot(refreshEnrolled = false)
        }
    }

    fun retryJob(jobId: Int) {
        scope.launch {
            try {
                container.api().retryDownload(jobId)
            } catch (_: Exception) {
            }
            refreshSnapshot(refreshEnrolled = false)
        }
    }

    // ---- Model (same logic as the web app) ------------------------------------
    val summaries = cached.map { courseSummaryFromEntity(it) }
    val cards = CourseCardModel.buildCourseCards(
        enrolled?.courses ?: emptyList(),
        summaries,
        jobs,
    )
    val programGroups = ProgramModel.localPrograms(programs, cached)
    val programMemberSlugs = ProgramModel.memberCourseSlugs(programGroups)
    val standalone = cards.localOnlyCards.filter { it.slug !in programMemberSlugs }
    val onlinePrograms = if (online && enrolled != null) {
        ProgramModel.onlinePrograms(
            enrolledPrograms = enrolled!!.programs,
            localProgramSlugs = programGroups.map { it.collectionSlug }.toSet(),
            localProgramTitles = programGroups.map { it.title.trim().lowercase() }.toSet(),
            enrolledSlugs = enrolled!!.courses.map { it.slug }.toSet(),
        )
    } else emptyList()
    val latestJobBySlug = jobs
        .groupBy { it.slug }
        .mapValues { (_, list) -> list.maxByOrNull { it.id } }

    val needle = query.trim().lowercase()
    fun matches(text: String) = needle.isBlank() || text.lowercase().contains(needle)
    val filteredEnrolled = cards.enrolledCards.filter { matches("${it.title} ${it.slug} ${it.partnerName ?: ""}") }
    val filteredStandalone = standalone.filter { matches("${it.title} ${it.slug} ${it.partnerName ?: ""}") }
    val filteredProgramGroups = programGroups.filter { matches(it.title) }
    val filteredOnlinePrograms = onlinePrograms.filter { matches("${it.title} ${it.slug} ${it.partnerName ?: ""}") }

    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(top = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                "My Courses",
                style = MaterialTheme.typography.headlineMedium,
                modifier = Modifier.weight(1f),
            )
            TextButton(enabled = !refreshing, onClick = {
                refreshing = true
                scope.launch {
                    try {
                        container.repository().refreshCatalog()
                        refreshSnapshot(refreshEnrolled = true)
                    } finally {
                        refreshing = false
                    }
                }
            }) { Text(if (refreshing) "Refreshing…" else "Refresh") }
        }
        Text(
            "Your learning programs, enrolled courses and downloads — continue learning offline.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            placeholder = { Text("Search courses and programs") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
        )
        ErrorBanner(serverError)

        if (loading) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
            return@Column
        }

        LazyVerticalGrid(
            columns = GridCells.Fixed(2),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            modifier = Modifier.fillMaxSize().padding(vertical = 8.dp),
        ) {
            if (!online && cached.isEmpty()) {
                item(span = { GridItemSpan(maxLineSpan) }) {
                    Text(
                        "Nothing here yet. Connect to your home network and tap Refresh to " +
                            "see your enrolled courses and download new ones.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }

            // ---- Specializations & Certificates --------------------------------
            if (filteredProgramGroups.isNotEmpty() || filteredOnlinePrograms.isNotEmpty()) {
                item(span = { GridItemSpan(maxLineSpan) }, key = "h-programs") {
                    SectionHeader("Specializations & Certificates")
                }
                items(filteredProgramGroups, key = { "p-${it.collectionSlug}" }) { group ->
                    ProgramCardView(
                        container = container,
                        group = group,
                        onClick = { onOpenProgram(group.collectionSlug) },
                    )
                }
                items(filteredOnlinePrograms, key = { "o-${it.slug}" }) { program ->
                    OnlineProgramCardView(
                        container = container,
                        program = program,
                        job = latestJobBySlug[program.slug],
                        pending = pending,
                        onDownloadAll = { startDownload(it, program = true) },
                        onRetry = { retryJob(it) },
                    )
                }
            }

            // ---- Enrolled courses ----------------------------------------------
            if (filteredEnrolled.isNotEmpty()) {
                item(span = { GridItemSpan(maxLineSpan) }, key = "h-enrolled") {
                    SectionHeader("Enrolled courses")
                }
                items(filteredEnrolled, key = { "e-${it.slug}" }) { card ->
                    CourseCardView(
                        container = container,
                        card = card,
                        onOpen = { card.localCourseId?.let(onOpenCourse) },
                        onDownload = { startDownload(it, program = false) },
                        onCancel = { cancelJob(it) },
                        onRetry = { retryJob(it) },
                        onOpenDownloads = onOpenDownloads,
                    )
                }
            }

            // ---- Downloaded courses --------------------------------------------
            if (filteredStandalone.isNotEmpty()) {
                item(span = { GridItemSpan(maxLineSpan) }, key = "h-downloaded") {
                    Column {
                        SectionHeader("Downloaded courses")
                        Text(
                            "Courses in your local library. They stay fully accessible without a connection.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
                items(filteredStandalone, key = { "d-${it.slug}" }) { card ->
                    CourseCardView(
                        container = container,
                        card = card,
                        onOpen = { card.localCourseId?.let(onOpenCourse) },
                        onDownload = { startDownload(it, program = false) },
                        onCancel = { cancelJob(it) },
                        onRetry = { retryJob(it) },
                        onOpenDownloads = onOpenDownloads,
                    )
                }
            }

            if (
                filteredEnrolled.isEmpty() && filteredStandalone.isEmpty() &&
                filteredProgramGroups.isEmpty() && filteredOnlinePrograms.isNotEmpty().not()
            ) {
                item(span = { GridItemSpan(maxLineSpan) }, key = "h-empty") {
                    Text(
                        if (needle.isBlank()) "Nothing here yet." else "No matches for \"$needle\".",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(vertical = 24.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun SectionHeader(title: String) {
    Text(
        title,
        style = MaterialTheme.typography.titleMedium,
        fontWeight = FontWeight.SemiBold,
        modifier = Modifier.padding(top = 8.dp),
    )
}

// ---- Card building blocks (DashboardCard.tsx / ProgramCard.tsx parity) -------

@Composable
private fun PosterThumb(
    container: AppContainer,
    slug: String,
    type: String,
    initials: String,
    modifier: Modifier = Modifier,
) {
    var bitmap by remember(slug, type) { mutableStateOf<PosterCache.Entry?>(PosterCache.get(slug, type)) }
    LaunchedEffect(slug, type) {
        if (bitmap == null) {
            val decoded = withContext(Dispatchers.IO) {
                runCatching {
                    val bytes = container.api().poster(slug, type).bytes()
                    BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                }.getOrNull()
            }
            if (decoded != null) {
                val entry = PosterCache.put(slug, type, decoded)
                bitmap = entry
            }
        }
    }
    Box(
        modifier
            .background(
                Brush.linearGradient(
                    listOf(
                        Color(0xFF0056D2), // brand-800
                        Color(0xFF2E7EE5), // brand-500
                    )
                )
            ),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            initials,
            style = MaterialTheme.typography.headlineSmall,
            color = Color.White.copy(alpha = 0.9f),
        )
        bitmap?.let {
            Image(
                bitmap = it.bitmap.asImageBitmap(),
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize(),
            )
        }
    }
}

/** Tiny in-memory poster cache shared across recompositions. */
private object PosterCache {
    class Entry(val bitmap: android.graphics.Bitmap)
    private val map = LinkedHashMap<String, Entry>()
    private const val MAX = 64

    fun get(slug: String, type: String): Entry? = map["$type:$slug"]
    fun put(slug: String, type: String, bitmap: android.graphics.Bitmap): Entry {
        val entry = Entry(bitmap)
        map["$type:$slug"] = entry
        if (map.size > MAX) map.remove(map.keys.first())
        return entry
    }
}

@Composable
private fun StateBadge(state: CourseCardState) {
    val (containerColor, contentColor) = when (state) {
        CourseCardState.AVAILABLE ->
            MaterialTheme.colorScheme.surfaceVariant to MaterialTheme.colorScheme.onSurfaceVariant
        CourseCardState.DOWNLOADING ->
            MaterialTheme.colorScheme.primaryContainer to MaterialTheme.colorScheme.onPrimaryContainer
        CourseCardState.PREPARING ->
            MaterialTheme.colorScheme.tertiaryContainer to MaterialTheme.colorScheme.onTertiaryContainer
        CourseCardState.FAILED ->
            MaterialTheme.colorScheme.errorContainer to MaterialTheme.colorScheme.onErrorContainer
        CourseCardState.NOT_STARTED, CourseCardState.IN_PROGRESS, CourseCardState.COMPLETED ->
            MaterialTheme.colorScheme.secondaryContainer to MaterialTheme.colorScheme.onSecondaryContainer
    }
    Surface(
        color = containerColor,
        contentColor = contentColor,
        shape = RoundedCornerShape(4.dp),
        modifier = Modifier.padding(top = 8.dp),
    ) {
        Text(
            stateLabel(state),
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
        )
    }
}

@Composable
private fun MeterBar(progress: Double, color: Color, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        LinearProgressIndicator(
            progress = { progress.toFloat().coerceIn(0f, 1f) },
            color = color,
            trackColor = MaterialTheme.colorScheme.surfaceVariant,
            modifier = Modifier.weight(1f).height(6.dp),
        )
        Spacer(Modifier.width(8.dp))
        Text(
            "${progress.toInt()}%",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
fun CardScaffold(
    onClick: (() -> Unit)?,
    content: @Composable () -> Unit,
) {
    Card(
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp),
        modifier = Modifier
            .fillMaxWidth()
            .clickable(enabled = onClick != null) { onClick?.invoke() },
    ) {
        Column {
            content()
        }
    }
}

private fun initialsOf(title: String): String =
    title.trim().split(Regex("\\s+")).take(3).mapNotNull { it.firstOrNull()?.uppercaseChar() }
        .joinToString("").ifBlank { "C" }

@Composable
fun ProgramCardView(container: AppContainer, group: ProgramGroup, onClick: () -> Unit) {
    CardScaffold(onClick) {
        PosterThumb(
            container = container,
            slug = group.collectionSlug,
            type = "program",
            initials = initialsOf(group.title),
            modifier = Modifier.fillMaxWidth().aspectRatio(16f / 9f),
        )
        Column(Modifier.padding(12.dp)) {
            Text(
                "Specialization · ${group.courseCount} courses",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.primary,
                fontWeight = FontWeight.Medium,
            )
            Text(
                group.title,
                style = MaterialTheme.typography.titleMedium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                "Learning Progress: ${formatPercent(group.progressPercent)}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 8.dp),
            )
            MeterBar(group.progressPercent, Color(0xFF10B981))
            Button(
                onClick = onClick,
                modifier = Modifier.fillMaxWidth().padding(top = 12.dp),
            ) { Text("View Courses") }
        }
    }
}

@Composable
fun OnlineProgramCardView(
    container: AppContainer,
    program: com.freemind.courseraoffline.data.api.EnrolledProgramOut,
    job: DownloadJobOut?,
    pending: Boolean,
    onDownloadAll: (String) -> Unit,
    onRetry: (Int) -> Unit,
) {
    val active = job?.status in setOf("queued", "running", "importing")
    val failed = job?.status == "failed"
    val allInLibrary = program.courseCount > 0 && program.inLibraryCourses >= program.courseCount

    CardScaffold(onClick = null) {
        PosterThumb(
            container = container,
            slug = program.slug,
            type = "program",
            initials = initialsOf(program.title),
            modifier = Modifier.fillMaxWidth().aspectRatio(16f / 9f),
        )
        Column(Modifier.padding(12.dp)) {
            program.partnerName?.let {
                Text(
                    it.uppercase(),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Text(
                program.title,
                style = MaterialTheme.typography.titleMedium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            if (program.description.isNotBlank()) {
                Text(
                    program.description,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            Text(
                buildString {
                    append("Specialization · ${program.courseCount} courses")
                    if (program.inLibraryCourses > 0) {
                        append(" · ${program.inLibraryCourses} of ${program.courseCount} in your library")
                    }
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 8.dp),
            )
            if (active) {
                MeterBar(job?.progress ?: 0.0, MaterialTheme.colorScheme.primary)
                if (job?.status == "importing") {
                    Text(
                        "Preparing course…",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.tertiary,
                    )
                }
            }
            Button(
                enabled = !pending && !active && !allInLibrary && !failed,
                onClick = { onDownloadAll(program.slug) },
                modifier = Modifier.fillMaxWidth().padding(top = 12.dp),
            ) {
                Text(
                    when {
                        allInLibrary -> "All courses in your library"
                        program.inLibraryCourses > 0 -> "Download remaining courses"
                        else -> "Download all courses"
                    }
                )
            }
            if (failed && job != null) {
                OutlinedButton(
                    onClick = { onRetry(job.id) },
                    modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                ) { Text("Retry download") }
                if (job.error.isNotBlank()) {
                    Text(
                        job.error,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
    }
}

@Composable
fun CourseCardView(
    container: AppContainer,
    card: CourseCard,
    onOpen: () -> Unit,
    onDownload: (String) -> Unit,
    onCancel: (Int) -> Unit,
    onRetry: (Int) -> Unit,
    onOpenDownloads: () -> Unit,
) {
    val titleClick = if (card.localCourseId != null) onOpen else null
    CardScaffold(titleClick) {
        PosterThumb(
            container = container,
            slug = card.slug,
            type = "course",
            initials = initialsOf(card.title),
            modifier = Modifier.fillMaxWidth().aspectRatio(16f / 9f),
        )
        Column(Modifier.padding(12.dp)) {
            card.partnerName?.let {
                Text(
                    it.uppercase(),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Text(
                card.title,
                style = MaterialTheme.typography.titleMedium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            if (card.description.isNotBlank()) {
                Text(
                    card.description,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            StateBadge(card.state)

            if (card.state == CourseCardState.DOWNLOADING || card.state == CourseCardState.PREPARING) {
                MeterBar(card.downloadProgress, MaterialTheme.colorScheme.primary, Modifier.padding(top = 8.dp))
                card.jobMessage?.let {
                    Text(
                        it,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
            if (card.state in setOf(CourseCardState.NOT_STARTED, CourseCardState.IN_PROGRESS, CourseCardState.COMPLETED)) {
                Text(
                    "Learning Progress: ${formatPercent(card.learningProgress)}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 8.dp),
                )
                MeterBar(card.learningProgress, Color(0xFF10B981))
            }
            if (card.state == CourseCardState.FAILED && card.jobMessage != null) {
                Text(
                    card.jobMessage!!,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }

            Column(Modifier.padding(top = 12.dp)) {
                if (card.state == CourseCardState.PREPARING) {
                    TextButton(onClick = onOpenDownloads, modifier = Modifier.fillMaxWidth()) {
                        Text("View import status")
                    }
                }
                when (card.state) {
                    CourseCardState.AVAILABLE -> Button(
                        onClick = { onDownload(card.slug) },
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text("Download") }
                    CourseCardState.DOWNLOADING -> OutlinedButton(
                        onClick = { card.jobId?.let(onCancel) },
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text("Cancel download") }
                    CourseCardState.FAILED -> Button(
                        onClick = { card.jobId?.let(onRetry) },
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text("Retry download") }
                    CourseCardState.NOT_STARTED -> Button(
                        onClick = onOpen,
                        enabled = card.localCourseId != null,
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text("Start Learning") }
                    CourseCardState.IN_PROGRESS -> Button(
                        onClick = onOpen,
                        enabled = card.localCourseId != null,
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text("Continue Learning") }
                    CourseCardState.COMPLETED -> Button(
                        onClick = onOpen,
                        enabled = card.localCourseId != null,
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text("Review Course") }
                    CourseCardState.PREPARING -> Unit
                }
            }
        }
    }
}
