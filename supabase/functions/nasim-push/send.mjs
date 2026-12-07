/* Dependency-free Web Push sender — RFC 8291 (aes128gcm payload
 * encryption) + RFC 8292 (VAPID ES256 authorization). Pure WebCrypto
 * + fetch, so the SAME code runs in the Deno Edge Function and in the
 * Node contract tests. The RFC details (HKDF info strings, header AAD,
 * final-record delimiter, ES256 raw r||s signature) are cross-validated
 * against the reference `web-push` implementation in
 * scripts/test_push_sender.mjs when it is installed. */

const encoder = new TextEncoder();

function b64uToBytes(value) {
  const pad = "=".repeat((4 - (value.length % 4)) % 4);
  const binary = atob(value.replace(/-/g, "+").replace(/_/g, "/") + pad);
  return Uint8Array.from(binary, (char) => char.charCodeAt(0));
}

function bytesToB64u(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function ecdhJwkPair(vapid) {
  const pub = b64uToBytes(vapid.publicKey); // 65 bytes: 0x04 || x || y
  if (pub.length !== 65 || pub[0] !== 4) throw new Error("VAPID public key must be a 65-byte uncompressed point");
  const priv = b64uToBytes(vapid.privateKey); // 32 bytes
  if (priv.length !== 32) throw new Error("VAPID private key must be 32 bytes");
  const jwkBase = { kty: "EC", crv: "P-256", x: bytesToB64u(pub.slice(1, 33)), y: bytesToB64u(pub.slice(33, 65)) };
  return { pubJwk: jwkBase, privJwk: { ...jwkBase, d: bytesToB64u(priv) } };
}

/* RFC 8292 — the `vapid t=<jwt>, k=<base64url pubkey>` header. */

export async function buildVapidAuthorization(endpointUrl, vapid, nowMs) {
  if (!vapid?.subject || !vapid.subject.startsWith("mailto:")) {
    throw new Error("VAPID subject must be a mailto: URI");
  }
  const claims = {
    aud: new URL(endpointUrl).origin,
    exp: Math.floor((nowMs ?? Date.now()) / 1000) + 12 * 3600, // ≤ 24 h per spec
    sub: vapid.subject,
  };
  const encode = (value) => bytesToB64u(encoder.encode(JSON.stringify(value)));
  const unsigned = `${encode({ typ: "JWT", alg: "ES256" })}.${encode(claims)}`;
  const key = await crypto.subtle.importKey(
    "jwk",
    ecdhJwkPair(vapid).privJwk,
    { name: "ECDSA", namedCurve: "P-256" },
    false,
    ["sign"],
  );
  const signature = new Uint8Array(
    await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, encoder.encode(unsigned)),
  );
  return `vapid t=${unsigned}.${bytesToB64u(signature)}, k=${vapid.publicKey}`;
}

/* RFC 8291 — encrypt a payload for one subscription's p256dh/auth keys.
 * Returns the full aes128gcm request body:
 *   salt(16) || rs(4, BE) || idlen(1) || ephemeral_pub(65) || ciphertext */

export async function encryptPayload(payloadBytes, subscriptionKeys) {
  const ephemeral = await crypto.subtle.generateKey(
    { name: "ECDH", namedCurve: "P-256" },
    true,
    ["deriveBits"],
  );
  const peerKey = await crypto.subtle.importKey(
    "raw",
    b64uToBytes(subscriptionKeys.p256dh),
    { name: "ECDH", namedCurve: "P-256" },
    false,
    [],
  );
  const secret = new Uint8Array(
    await crypto.subtle.deriveBits({ name: "ECDH", public: peerKey }, ephemeral.privateKey, 256),
  );
  const authSecret = b64uToBytes(subscriptionKeys.auth);
  const ephemeralPub = new Uint8Array(await crypto.subtle.exportKey("raw", ephemeral.publicKey));

  /* RFC 8291 §3.3 — two derivation stages (verified against the
   * reference web-push/http_ece implementation):
   *   ikm   = HKDF(salt=auth_secret, IKM=ecdh_secret,
   *                info="WebPush: info\0" || receiver_pub(65) || sender_pub(65),
   *                32)
   *   CEK   = HKDF(salt=<header salt>, IKM=ikm,
   *                info="Content-Encoding: aes128gcm\0", 16)
   *   NONCE = HKDF(salt=<header salt>, IKM=ikm,
   *                info="Content-Encoding: nonce\0", 12)
   * The per-message salt enters the SECOND stage only. */
  const baseKey = await crypto.subtle.importKey("raw", secret, "HKDF", false, ["deriveBits"]);
  const webpushInfo = new Uint8Array(
    14 + 65 + 65, // "WebPush: info\0" + receiver + sender
  );
  webpushInfo.set(encoder.encode("WebPush: info\0"), 0);
  webpushInfo.set(b64uToBytes(subscriptionKeys.p256dh), 14);
  webpushInfo.set(ephemeralPub, 14 + 65);
  const ikm = new Uint8Array(await crypto.subtle.deriveBits(
    { name: "HKDF", hash: "SHA-256", salt: authSecret, info: webpushInfo },
    baseKey,
    256,
  ));

  const salt = crypto.getRandomValues(new Uint8Array(16));
  const ikmKey = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  const derive = async (info, bits) => new Uint8Array(await crypto.subtle.deriveBits(
    { name: "HKDF", hash: "SHA-256", salt, info: encoder.encode(info) },
    ikmKey,
    bits,
  ));
  const cek = await derive("Content-Encoding: aes128gcm\0", 128);
  const nonce = await derive("Content-Encoding: nonce\0", 96);

  const recordSize = 4096;
  const header = new Uint8Array(21 + ephemeralPub.length);
  header.set(salt, 0); // fresh salt per message
  new DataView(header.buffer).setUint32(16, recordSize);
  header[20] = ephemeralPub.length;
  header.set(ephemeralPub, 21);

  // Single record: plaintext || 0x02 (final-record delimiter); capacity
  // per record is rs - 17 (16-byte GCM tag + 1-byte delimiter).
  const plaintext = new Uint8Array(payloadBytes.length + 1);
  plaintext.set(payloadBytes, 0);
  plaintext[payloadBytes.length] = 2;
  if (plaintext.length > recordSize - 17) throw new Error("payload too large for a single record");

  const cekKey = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  // No additional authenticated data — the reference http_ece/web-push
  // implementation (interop-tested against every real browser push
  // service) encrypts the record with an empty AAD; confirmed
  // byte-for-byte in scripts/test_push_sender.mjs.
  const ciphertext = new Uint8Array(await crypto.subtle.encrypt(
    { name: "AES-GCM", iv: nonce, tagLength: 128 },
    cekKey,
    plaintext,
  ));

  const body = new Uint8Array(header.length + ciphertext.length);
  body.set(header, 0);
  body.set(ciphertext, header.length);
  return body;
}

/* Send one notification; resolves {ok, status} — 404/410 mean the
 * subscription is dead and the caller should delete its row. */

export async function sendPush(subscription, payloadText, vapid, fetchImpl) {
  const authorization = await buildVapidAuthorization(subscription.endpoint, vapid);
  const body = await encryptPayload(encoder.encode(payloadText), subscription.keys);
  const response = await (fetchImpl ?? fetch)(subscription.endpoint, {
    method: "POST",
    redirect: "error",
    signal: AbortSignal.timeout(15000),
    headers: {
      Authorization: authorization,
      "Content-Encoding": "aes128gcm",
      "Content-Type": "application/octet-stream",
      TTL: "604800", // keep at most a week if the device is offline
      Urgency: "normal",
    },
    body,
  });
  return { ok: response.ok, status: response.status };
}
