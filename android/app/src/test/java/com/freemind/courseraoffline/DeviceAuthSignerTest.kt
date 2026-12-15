package com.freemind.courseraoffline

import com.freemind.courseraoffline.data.auth.DeviceAuthSigner
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.security.KeyPairGenerator
import java.security.Signature
import java.security.spec.ECGenParameterSpec
import java.util.Base64

/**
 * Roundtrip proof for the device-auth wire format: the app signs with
 * `SHA256withECDSA` over the nonce; the verifier uses the matching public key.
 * The server side (Python cryptography, ECDSA P-256) accepts the same DER
 * signature encoding — cross-language compatibility is covered by the live
 * pairing acceptance test against the backend.
 */
class DeviceAuthSignerTest {

    private fun generateKeyPair(): Pair<java.security.PrivateKey, java.security.PublicKey> {
        val generator = KeyPairGenerator.getInstance("EC")
        generator.initialize(ECGenParameterSpec("secp256r1"))
        val pair = generator.generateKeyPair()
        return pair.private to pair.public
    }

    @Test
    fun `signs nonce verifiable with the matching public key`() {
        val (privateKey, publicKey) = generateKeyPair()
        val pem = buildString {
            append("-----BEGIN PRIVATE KEY-----\n")
            append(Base64.getMimeEncoder().encodeToString(privateKey.encoded))
            append("\n-----END PRIVATE KEY-----\n")
        }
        val nonce = "a3f".repeat(64).substring(0, 64) // 64 hex chars like the server nonce
        val signature = DeviceAuthSigner.sign(pem, nonce)

        val verifier = Signature.getInstance("SHA256withECDSA")
        verifier.initVerify(publicKey)
        verifier.update(nonce.toByteArray(Charsets.UTF_8))
        assertTrue(verifier.verify(Base64.getDecoder().decode(signature)))
    }

    @Test
    fun `signature changes with the message`() {
        val (privateKey, _) = generateKeyPair()
        val pem = "-----BEGIN PRIVATE KEY-----\n" +
            Base64.getMimeEncoder().encodeToString(privateKey.encoded) +
            "\n-----END PRIVATE KEY-----"
        assertNotEquals(DeviceAuthSigner.sign(pem, "nonce-1"), DeviceAuthSigner.sign(pem, "nonce-2"))
    }

    @Test
    fun `rejects tampered nonce`() {
        val (privateKey, publicKey) = generateKeyPair()
        val pem = "-----BEGIN PRIVATE KEY-----\n" +
            Base64.getMimeEncoder().encodeToString(privateKey.encoded) +
            "\n-----END PRIVATE KEY-----"
        val signature = DeviceAuthSigner.sign(pem, "original-nonce")
        val verifier = Signature.getInstance("SHA256withECDSA")
        verifier.initVerify(publicKey)
        verifier.update("tampered-nonce".toByteArray(Charsets.UTF_8))
        assertTrue("tampered nonce must not verify", !verifier.verify(Base64.getDecoder().decode(signature)))
    }

    @Test
    fun `parses pem with crlf and surrounding whitespace`() {
        val (privateKey, publicKey) = generateKeyPair()
        val rawPem = "-----BEGIN PRIVATE KEY-----\r\n" +
            Base64.getMimeEncoder().encodeToString(privateKey.encoded) +
            "\r\n-----END PRIVATE KEY-----\r\n"
        val nonce = "crlf-tolerance-nonce"
        val signature = DeviceAuthSigner.sign(rawPem, nonce)
        val verifier = Signature.getInstance("SHA256withECDSA")
        verifier.initVerify(publicKey)
        verifier.update(nonce.toByteArray(Charsets.UTF_8))
        assertTrue(verifier.verify(Base64.getDecoder().decode(signature)))
    }
}
