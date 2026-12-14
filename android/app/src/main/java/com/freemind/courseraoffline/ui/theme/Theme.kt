package com.freemind.courseraoffline.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Netflix-style dark palette; the app is always dark-mode friendly.
private val DarkScheme = darkColorScheme(
    primary = Color(0xFFE50914),
    onPrimary = Color.White,
    secondary = Color(0xFF5C7CFA),
    onSecondary = Color.White,
    background = Color(0xFF0B0F19),
    onBackground = Color(0xFFE5E9F0),
    surface = Color(0xFF141A26),
    onSurface = Color(0xFFE5E9F0),
    surfaceVariant = Color(0xFF1D2735),
    onSurfaceVariant = Color(0xFFA8B3C4),
)

@Composable
fun CourseraOfflineTheme(content: @Composable () -> Unit) {
    // Dark-first design: the palette is dark even in light system mode (offline study).
    MaterialTheme(
        colorScheme = DarkScheme,
        content = content,
    )
}
