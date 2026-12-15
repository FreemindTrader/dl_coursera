package com.freemind.courseraoffline.download

import java.net.URI

/**
 * Decides how many parallel download lanes the sync worker uses.
 *
 * LAN (same Wi-Fi as the server): the whole queue runs in parallel — the NAS sits
 * behind 10 Gb fibre and Wi-Fi 6, so a 2-lane cap only wastes throughput.
 * Remote/cellular: the user-configured concurrency applies (default 2) to avoid
 * saturating mobile data and battery.
 */
object DownloadLanes {

    /**
     * True when downloads should run at full parallel speed.
     *
     * @param serverUrl the configured server URL (its host is checked because a
     *   private-address server means the phone is talking to the LAN, even when the
     *   emulator or a VPN presents the network as metered).
     * @param unmeteredNetwork true when the active network reports NOT_METERED.
     */
    fun fullSpeed(serverUrl: String, unmeteredNetwork: Boolean): Boolean {
        if (unmeteredNetwork) return true
        return isPrivateHost(serverUrl)
    }

    /** IPv4 private/loopback hosts and bare local names, mirroring the server rules. */
    fun isPrivateHost(serverUrl: String): Boolean {
        return try {
            val host = URI(serverUrl.trim()).host ?: return false
            if (host == "localhost" || host.endsWith(".local") || !host.contains('.')) return true
            val parts = host.split('.').mapNotNull { it.toIntOrNull() }
            parts.size == 4 && (
                parts[0] == 10 ||
                    (parts[0] == 192 && parts[1] == 168) ||
                    (parts[0] == 172 && parts[1] in 16..31) ||
                    parts[0] == 127
                )
        } catch (_: Exception) {
            false
        }
    }
}
