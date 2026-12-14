package com.freemind.courseraoffline.data.api

import okhttp3.ResponseBody
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query
import retrofit2.http.Streaming

/** Retrofit interface for the verified NAS API (see android/docs/API-CONTRACT.md). */
interface CourseraApi {
    @GET("api/health")
    suspend fun health(): HealthOut

    @GET("api/library/courses")
    suspend fun courses(
        @Query("limit") limit: Int = 200,
        @Query("offset") offset: Int = 0,
    ): CourseListOut

    @GET("api/library/courses/{courseId}")
    suspend fun course(@Path("courseId") courseId: Int): CourseDetailOut

    @GET("api/library/lessons/{lessonId}/resources")
    suspend fun lessonResources(@Path("lessonId") lessonId: Int): List<ResourceOut>

    @GET("api/library/lessons/{lessonId}/subtitles")
    suspend fun subtitles(
        @Path("lessonId") lessonId: Int,
        @Query("language") language: String? = null,
    ): ResponseBody

    @GET("api/library/lessons/{lessonId}/reading")
    suspend fun reading(@Path("lessonId") lessonId: Int): ResponseBody

    @GET("api/library/lessons/{lessonId}/transcript")
    suspend fun transcript(@Path("lessonId") lessonId: Int): ResponseBody

    @GET("api/artwork/{courseId}")
    suspend fun artwork(@Path("courseId") courseId: Int): ResponseBody

    @GET("api/progress/lessons/{lessonId}")
    suspend fun lessonProgress(@Path("lessonId") lessonId: Int): ProgressOut

    @PUT("api/progress/lessons/{lessonId}")
    suspend fun putLessonProgress(
        @Path("lessonId") lessonId: Int,
        @Body payload: ProgressUpdate,
    ): ProgressOut

    @GET("api/progress/courses/{courseId}")
    suspend fun courseProgress(@Path("courseId") courseId: Int): CourseProgressOut
}
