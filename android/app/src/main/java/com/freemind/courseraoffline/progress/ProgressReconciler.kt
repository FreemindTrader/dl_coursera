package com.freemind.courseraoffline.progress

/**
 * Pure progress-reconciliation policy (unit tested). Runs on the phone when it
 * reconnects to the NAS.
 *
 * Conflict policy (documented and tested):
 *  1. Completion is preserved where safe: if either side completed the lesson, the
 *     result is completed, and the position is the larger of the two.
 *  2. If neither side completed, the NEWER `updated_at` wins; on a tie the larger
 *     position wins (handles simultaneous playback where one side is ahead).
 *  3. The phone pushes to the server only when the decision is `PUSH_LOCAL`.
 */
data class PlaybackState(
    val completed: Boolean,
    val positionSeconds: Double,
    val updatedAtMs: Long?,
)

data class Reconciled(
    val pushLocal: Boolean,
    val finalLocal: PlaybackState,
)

object ProgressReconciler {

    fun reconcile(local: PlaybackState, server: PlaybackState?): Reconciled {
        if (server == null) {
            return Reconciled(pushLocal = true, finalLocal = local)
        }

        // Case 1: either side completed → keep completed, max position.
        if (local.completed || server.completed) {
            val final = PlaybackState(
                completed = true,
                positionSeconds = maxOf(local.positionSeconds, server.positionSeconds),
                updatedAtMs = newerOf(local.updatedAtMs, server.updatedAtMs),
            )
            return Reconciled(
                pushLocal = needsPush(local, final),
                finalLocal = final,
            )
        }

        // Case 2: both in progress → newer wins; tie → larger position wins.
        val localTime = local.updatedAtMs ?: 0L
        val serverTime = server.updatedAtMs ?: 0L
        val winner = when {
            localTime > serverTime -> local
            serverTime > localTime -> server
            local.positionSeconds >= server.positionSeconds -> local
            else -> server
        }
        val final = PlaybackState(
            completed = winner.completed,
            positionSeconds = winner.positionSeconds,
            updatedAtMs = winner.updatedAtMs,
        )
        return Reconciled(
            pushLocal = winner === local && needsPush(local, final),
            finalLocal = final,
        )
    }

    private fun needsPush(local: PlaybackState, final: PlaybackState): Boolean =
        local.completed != final.completed ||
            (local.positionSeconds - final.positionSeconds).let { it > 0.5 || it < -0.5 }

    private fun newerOf(a: Long?, b: Long?): Long? = maxOf(a ?: 0L, b ?: 0L).takeIf { it > 0 }
}
