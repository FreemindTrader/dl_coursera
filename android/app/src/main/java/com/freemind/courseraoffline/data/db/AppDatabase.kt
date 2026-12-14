package com.freemind.courseraoffline.data.db

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

@Database(
    entities = [
        CourseEntity::class,
        LessonEntity::class,
        ResourceEntity::class,
        PendingProgressEntity::class,
        SyncStateEntity::class,
    ],
    version = 1,
    exportSchema = false,
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun courseDao(): CourseDao
    abstract fun pendingProgressDao(): PendingProgressDao
    abstract fun syncStateDao(): SyncStateDao

    companion object {
        fun build(context: Context): AppDatabase =
            Room.databaseBuilder(context, AppDatabase::class.java, "coursera-offline.db")
                .fallbackToDestructiveMigrationOnDowngrade()
                .build()
    }
}
