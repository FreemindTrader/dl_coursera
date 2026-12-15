package com.freemind.courseraoffline

import com.freemind.courseraoffline.download.DownloadLanes
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DownloadLanesTest {

    @Test
    fun `unmetered wifi always runs full speed`() {
        assertTrue(DownloadLanes.fullSpeed("http://dgnas.pcguard.com:8484", unmeteredNetwork = true))
        assertTrue(DownloadLanes.fullSpeed("https://example.org", unmeteredNetwork = true))
    }

    @Test
    fun `private server host implies lan even on metered network`() {
        assertTrue(DownloadLanes.fullSpeed("http://10.86.12.88:8484", unmeteredNetwork = false))
        assertTrue(DownloadLanes.fullSpeed("http://192.168.1.50:8000", unmeteredNetwork = false))
        assertTrue(DownloadLanes.fullSpeed("http://172.20.3.4", unmeteredNetwork = false))
        assertTrue(DownloadLanes.fullSpeed("http://nas.local:8484", unmeteredNetwork = false))
    }

    @Test
    fun `public host on metered network keeps the concurrency setting`() {
        assertFalse(DownloadLanes.fullSpeed("https://dgnas.pcguard.com:8484", unmeteredNetwork = false))
        assertFalse(DownloadLanes.fullSpeed("https://example.org", unmeteredNetwork = false))
    }

    @Test
    fun `malformed urls never enable full speed on metered networks`() {
        assertFalse(DownloadLanes.fullSpeed("not a url", unmeteredNetwork = false))
        assertFalse(DownloadLanes.fullSpeed("", unmeteredNetwork = false))
    }

    @Test
    fun `private host parsing mirrors the server url rules`() {
        assertTrue(DownloadLanes.isPrivateHost("http://127.0.0.1:8000"))
        assertFalse(DownloadLanes.isPrivateHost("http://11.0.0.1"))
        assertFalse(DownloadLanes.isPrivateHost("http://10.0.0"))
    }
}
