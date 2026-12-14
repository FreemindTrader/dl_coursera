package com.freemind.courseraoffline.download

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context

object SyncNotifications {
    const val CHANNEL_ID = "content_sync"

    fun ensureChannel(context: Context) {
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (manager.getNotificationChannel(CHANNEL_ID) == null) {
            manager.createNotificationChannel(
                NotificationChannel(
                    CHANNEL_ID,
                    "Course downloads",
                    NotificationManager.IMPORTANCE_LOW,
                )
            )
        }
    }
}
