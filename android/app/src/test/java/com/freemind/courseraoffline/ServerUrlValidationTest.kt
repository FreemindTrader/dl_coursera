package com.freemind.courseraoffline

import com.freemind.courseraoffline.ui.settings.isValidServerUrl
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Security guardrails for the user-editable server URL. */
class ServerUrlValidationTest {

    @Test
    fun `private LAN addresses are accepted over http`() {
        assertTrue(isValidServerUrl("http://10.86.12.88:8484"))
        assertTrue(isValidServerUrl("http://192.168.1.50:8484"))
        assertTrue(isValidServerUrl("http://172.16.5.4"))
        assertTrue(isValidServerUrl("http://127.0.0.1:8484"))
        assertTrue(isValidServerUrl("http://nas.local:8484"))
    }

    @Test
    fun `public hosts must use https`() {
        assertFalse(isValidServerUrl("http://my-nas.example.com:8484"))
        assertFalse(isValidServerUrl("http://203.0.113.7:8484"))
        assertTrue(isValidServerUrl("https://my-nas.example.com"))
    }

    @Test
    fun `credentials in the url are rejected`() {
        assertFalse(isValidServerUrl("http://user:pass@10.86.12.88:8484"))
    }

    @Test
    fun `garbage urls are rejected`() {
        assertFalse(isValidServerUrl("not a url"))
        assertFalse(isValidServerUrl("ftp://10.86.12.88"))
        assertFalse(isValidServerUrl(""))
    }
}
