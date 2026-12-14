package com.freemind.courseraoffline

import com.freemind.courseraoffline.progress.PlaybackState
import com.freemind.courseraoffline.progress.ProgressReconciler
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Conflict-resolution tests for phone <-> NAS progress sync.
 * Policy: completion is preserved; newer updated_at wins; ties go to the larger position.
 */
class ProgressReconcilerTest {

    @Test
    fun `no server state pushes local`() {
        val local = PlaybackState(completed = true, positionSeconds = 60.0, updatedAtMs = 100)
        val result = ProgressReconciler.reconcile(local, null)
        assertTrue(result.pushLocal)
        assertEquals(local, result.finalLocal)
    }

    @Test
    fun `local completion is pushed even when server is stale and unfinished`() {
        val local = PlaybackState(true, 120.0, updatedAtMs = 2000)
        val server = PlaybackState(false, 30.0, updatedAtMs = 1000)
        val result = ProgressReconciler.reconcile(local, server)
        assertTrue(result.pushLocal)
        assertTrue(result.finalLocal.completed)
        assertEquals(120.0, result.finalLocal.positionSeconds, 0.01)
    }

    @Test
    fun `server completion is preserved and the phone adopts it without pushing`() {
        val local = PlaybackState(false, 40.0, updatedAtMs = 900)
        val server = PlaybackState(true, 200.0, updatedAtMs = 500)
        val result = ProgressReconciler.reconcile(local, server)
        assertFalse(result.pushLocal)
        assertTrue(result.finalLocal.completed)
        assertEquals(200.0, result.finalLocal.positionSeconds, 0.01)
    }

    @Test
    fun `newer server progress wins when both in progress`() {
        val local = PlaybackState(false, 10.0, updatedAtMs = 1000)
        val server = PlaybackState(false, 80.0, updatedAtMs = 5000)
        val result = ProgressReconciler.reconcile(local, server)
        assertFalse(result.pushLocal)
        assertEquals(80.0, result.finalLocal.positionSeconds, 0.01)
    }

    @Test
    fun `newer local progress wins and is pushed`() {
        val local = PlaybackState(false, 95.0, updatedAtMs = 9000)
        val server = PlaybackState(false, 30.0, updatedAtMs = 2000)
        val result = ProgressReconciler.reconcile(local, server)
        assertTrue(result.pushLocal)
        assertEquals(95.0, result.finalLocal.positionSeconds, 0.01)
    }

    @Test
    fun `timestamp tie goes to the larger position`() {
        val local = PlaybackState(false, 42.0, updatedAtMs = 1000)
        val server = PlaybackState(false, 17.0, updatedAtMs = 1000)
        val result = ProgressReconciler.reconcile(local, server)
        assertTrue(result.pushLocal)
        assertEquals(42.0, result.finalLocal.positionSeconds, 0.01)
    }

    @Test
    fun `completion survives regardless of timestamps`() {
        // Phone completed long ago; desktop just started playing again.
        val local = PlaybackState(true, 500.0, updatedAtMs = 100)
        val server = PlaybackState(false, 10.0, updatedAtMs = 99999)
        val result = ProgressReconciler.reconcile(local, server)
        assertTrue(result.pushLocal)
        assertTrue(result.finalLocal.completed)
    }

    @Test
    fun `missing timestamps fall back to position comparison`() {
        val local = PlaybackState(false, 5.0, updatedAtMs = null)
        val server = PlaybackState(false, 70.0, updatedAtMs = null)
        val result = ProgressReconciler.reconcile(local, server)
        assertFalse(result.pushLocal)
        assertEquals(70.0, result.finalLocal.positionSeconds, 0.01)
    }
}
