package com.freemind.courseraoffline.data.auth

import java.security.KeyFactory
import java.security.Signature
import java.security.spec.PKCS8EncodedKeySpec
import java.util.Base64

/**
 * Signs server nonces with the paired device's ECDSA P-256 private key.
 *
 * Pure JVM code (no Android runtime) so the sign/verify roundtrip is covered by
 * unit tests. The server verifies with `cryptography` (`ec.ECDSA(SHA256)`), which
 * expects the same DER signature encoding that `SHA256withECDSA` produces.
 */
object DeviceAuthSigner {

    /** Returns the nonce signed with the PKCS#8 private key, base64-encoded. */
    fun sign(privateKeyPem: String, nonce: String): String {
        val privateKey = loadPrivateKey(privateKeyPem)
        val signature = Signature.getInstance("SHA256withECDSA")
        signature.initSign(privateKey)
        signature.update(nonce.toByteArray(Charsets.UTF_8))
        return Base64.getEncoder().encodeToString(signature.sign())
    }

    fun loadPrivateKey(privateKeyPem: String): java.security.PrivateKey {
        val body = privateKeyPem
            .replace("-----BEGIN PRIVATE KEY-----", "")
            .replace("-----END PRIVATE KEY-----", "")
            .replace("\r", "")
            .replace("\n", "")
            .trim()
        val der = Base64.getMimeDecoder().decode(body)
        val keyFactory = KeyFactory.getInstance("EC")
        return keyFactory.generatePrivate(PKCS8EncodedKeySpec(der))
    }
}
