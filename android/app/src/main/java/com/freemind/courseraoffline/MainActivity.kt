package com.freemind.courseraoffline

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.vectorResource
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.freemind.courseraoffline.ui.courses.CourseDetailScreen
import com.freemind.courseraoffline.ui.courses.MyCoursesScreen
import com.freemind.courseraoffline.ui.courses.ProgramDetailScreen
import com.freemind.courseraoffline.ui.downloads.DownloadsScreen
import com.freemind.courseraoffline.ui.home.HomeScreen
import com.freemind.courseraoffline.ui.player.PlayerScreen
import com.freemind.courseraoffline.ui.reading.ReadingScreen
import com.freemind.courseraoffline.ui.settings.SettingsScreen
import com.freemind.courseraoffline.ui.theme.CourseraOfflineTheme

object Routes {
    const val HOME = "home"
    const val MY_COURSES = "my-courses"
    const val PROGRAM_DETAIL = "program/{collectionSlug}"
    const val COURSE_DETAIL = "course/{courseId}"
    const val DOWNLOADS = "downloads"
    const val SETTINGS = "settings"
    const val PLAYER = "player/{lessonId}"
    const val READING = "reading/{lessonId}"

    fun course(courseId: Int) = "course/$courseId"
    fun program(collectionSlug: String) = "program/$collectionSlug"
    fun player(lessonId: Int) = "player/$lessonId"
    fun reading(lessonId: Int) = "reading/$lessonId"
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val container = (application as CourseraOfflineApp).container
        setContent {
            CourseraOfflineTheme {
                AppScaffold(container)
            }
        }
    }
}

private data class Tab(val route: String, val label: String, val iconRes: Int)

@Composable
fun AppScaffold(container: AppContainer) {
    val navController = rememberNavController()
    val backStack by navController.currentBackStackEntryAsState()
    val currentRoute = backStack?.destination?.route

    val tabs = listOf(
        Tab(Routes.HOME, "Home", R.drawable.ic_tab_home),
        Tab(Routes.MY_COURSES, "My Courses", R.drawable.ic_tab_courses),
        Tab(Routes.DOWNLOADS, "Downloads", R.drawable.ic_tab_downloads),
        Tab(Routes.SETTINGS, "Settings", R.drawable.ic_tab_settings),
    )

    // Full-screen routes (player/reading) hide the bottom bar.
    val showBar = currentRoute in tabs.map { it.route }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = {
            if (showBar) {
                NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                    for (tab in tabs) {
                        NavigationBarItem(
                            selected = currentRoute == tab.route,
                            onClick = {
                                navController.navigate(tab.route) {
                                    popUpTo(navController.graph.findStartDestination().id) { saveState = true }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            },
                            icon = {
                                Icon(
                                    ImageVector.vectorResource(tab.iconRes),
                                    contentDescription = tab.label,
                                )
                            },
                            label = { Text(tab.label) },
                        )
                    }
                }
            }
        },
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = Routes.HOME,
            modifier = Modifier.padding(padding),
        ) {
            composable(Routes.HOME) {
                HomeScreen(container) { courseId -> navController.navigate(Routes.course(courseId)) }
            }
            composable(Routes.MY_COURSES) {
                MyCoursesScreen(
                    container = container,
                    onOpenCourse = { courseId -> navController.navigate(Routes.course(courseId)) },
                    onOpenProgram = { slug -> navController.navigate(Routes.program(slug)) },
                    onOpenDownloads = {
                        navController.navigate(Routes.DOWNLOADS) {
                            popUpTo(navController.graph.findStartDestination().id) { saveState = true }
                            launchSingleTop = true
                            restoreState = true
                        }
                    },
                )
            }
            composable(Routes.PROGRAM_DETAIL) { entry ->
                val slug = entry.arguments?.getString("collectionSlug") ?: return@composable
                ProgramDetailScreen(
                    container = container,
                    collectionSlug = slug,
                    onBack = { navController.popBackStack() },
                    onOpenCourse = { courseId -> navController.navigate(Routes.course(courseId)) },
                )
            }
            composable(Routes.COURSE_DETAIL) { entry ->
                val courseId = entry.arguments?.getString("courseId")?.toIntOrNull() ?: return@composable
                CourseDetailScreen(
                    container = container,
                    courseId = courseId,
                    onBack = { navController.popBackStack() },
                    onPlayLesson = { lessonId -> navController.navigate(Routes.player(lessonId)) },
                    onOpenReading = { lessonId -> navController.navigate(Routes.reading(lessonId)) },
                )
            }
            composable(Routes.DOWNLOADS) {
                DownloadsScreen(container)
            }
            composable(Routes.SETTINGS) {
                SettingsScreen(container)
            }
            composable(Routes.PLAYER) { entry ->
                val lessonId = entry.arguments?.getString("lessonId")?.toIntOrNull() ?: return@composable
                PlayerScreen(container, lessonId, onBack = { navController.popBackStack() })
            }
            composable(Routes.READING) { entry ->
                val lessonId = entry.arguments?.getString("lessonId")?.toIntOrNull() ?: return@composable
                ReadingScreen(container, lessonId, onBack = { navController.popBackStack() })
            }
        }
    }
}
