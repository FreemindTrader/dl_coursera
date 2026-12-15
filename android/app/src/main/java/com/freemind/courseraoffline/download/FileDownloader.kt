package com.freemind.courseraoffline.download

import android.util.Log
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.io.RandomAccessFile

/**
 * Streams a resource from the NAS to app-private storage with HTTP Range resume.
 *
 * Resume protocol (verified against the live backend, see docs/API-CONTRACT.md):
 *  1. If a `.part` file exists with prior validators (ETag / Last-Modified), send
 *     `Range: bytes=<len>-` and require `206` + a matching `Content-Range` start
 *     and the SAME validators before appending.
 *  2. Any mismatch → delete the `.part` file and restart from byte 0 (never corrupt).
 *  3. On success, validate the final size against `Content-Length`, then atomically
 *     rename `.part` to the final file.
 */
class FileDownloader(
    private val client: OkHttpClient,
    private val baseUrl: String,
    private val onProgress: (bytesDownloaded: Long, bytesTotal: Long) -> Unit,
) {
    data class Result(val file: File, val bytesTotal: Long, val etag: String?, val lastModified: String?)

    @Throws(IOException::class)
    suspend fun download(
        remotePath: String,
        destination: File,
        existingPart: File?,
        existingEtag: String?,
        existingLastModified: String?,
        isCancelled: () -> Boolean,
        onProgress: (bytesDownloaded: Long, bytesTotal: Long) -> Unit = this.onProgress,
    ): Result = withContext(Dispatchers.IO) {
        val part = File(destination.parentFile, destination.name + ".part")
        var resumeFrom = 0L
        if (
            existingPart != null && existingPart.isFile &&
            (existingEtag != null || existingLastModified != null)
        ) {
            resumeFrom = existingPart.length()
        }

        val request = Request.Builder()
            .url(baseUrl.trimEnd('/') + remotePath)
            .apply {
                if (resumeFrom > 0) header("Range", "bytes=$resumeFrom-")
                // Validators from the prior request prove the file identity.
                existingEtag?.let { if (resumeFrom > 0) header("If-Range", it) }
                if (resumeFrom > 0 && existingEtag == null) {
                    existingLastModified?.let { header("If-Range", it) }
                }
            }
            .build()

        val response = client.newCall(request).execute()
        response.use { resp ->
            if (!resp.isSuccessful) throw IOException("HTTP ${resp.code} for $remotePath")
            val etag = resp.header("ETag")
            val lastModified = resp.header("Last-Modified")

            val resuming = resumeFrom > 0
            if (resuming) {
                if (resp.code != 206) {
                    // Server ignored the range or the file changed — restart safely.
                    part.delete()
                    resumeFrom = 0
                } else {
                    val contentRange = resp.header("Content-Range") ?: throw IOException(
                        "206 without Content-Range for $remotePath"
                    )
                    // Accept both "bytes=N-..." and the space form "bytes N-M/total"
                    // (Starlette/uvicorn emit the space form).
                    val rangeStart = parseContentRangeStart(contentRange)
                    if (rangeStart != resumeFrom) {
                        part.delete()
                        resumeFrom = 0
                    }
                }
            }

            val contentLength = if (resp.code == 206) {
                parseContentRangeTotal(resp.header("Content-Range"))
                    ?: (resumeFrom + (resp.body?.contentLength() ?: -1L))
            } else {
                resp.body?.contentLength() ?: -1L
            }

            val body = resp.body ?: throw IOException("Empty body for $remotePath")

            // Append when a valid resume is in flight; overwrite otherwise.
            var bytesDone = resumeFrom
            RandomAccessFile(part, "rw").use { out ->
                out.seek(bytesDone)
                val buffer = ByteArray(64 * 1024)
                body.byteStream().use { input ->
                    while (true) {
                        if (isCancelled()) throw IOException("cancelled")
                        val read = input.read(buffer)
                        if (read == -1) break
                        out.write(buffer, 0, read)
                        bytesDone += read
                        if (contentLength > 0) onProgress(bytesDone, contentLength)                    }
                }
            }

            if (contentLength > 0 && bytesDone != contentLength) {
                throw IOException("Size mismatch for $remotePath: got $bytesDone of $contentLength")
            }
            val tmpEtag = etag
            val tmpLast = lastModified
            if (!part.renameTo(destination)) {
                throw IOException("Could not finalize $destination")
            }
            Log.d(TAG, "downloaded $remotePath -> $destination ($bytesDone bytes)")
            Result(destination, bytesDone, tmpEtag, tmpLast)
        }
    }

    private fun parseContentRangeTotal(value: String?): Long? {
        // "bytes 100-999/1234" or "bytes 100-999/1234" -> 1234
        val total = value?.substringAfter('/')?.toLongOrNull() ?: return null
        return if (total > 0) total else null
    }

    private fun parseContentRangeStart(value: String): Long? {
        // "bytes 100-999/1234" or "bytes=100-999/1234" -> 100
        val match = Regex("bytes[=\\s]+(\\d+)-").find(value.trim()) ?: return null
        return match.groupValues[1].toLongOrNull()
    }

    companion object {
        private const val TAG = "FileDownloader"
    }
}
