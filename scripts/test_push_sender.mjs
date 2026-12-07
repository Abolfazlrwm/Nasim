/* End-to-end contract tests for NASIM's dependency-free push sender:
 *   npm install --prefix scripts/push-e2e   (one dev-only reference dep)
 *   node scripts/test_push_sender.mjs
 *
 * The sender (supabase/functions/nasim-push/send.mjs) is pure WebCrypto;
 * CI can't reach a real push service, so the tests do the next best
 * thing with full honesty:
 *  1. a local HTTP endpoint stands in for the push service;
 *  2. an RFC 8291 DECRYPTOR written independently (node:crypto) opens
 *     every captured request body — if the crypto were wrong, nothing
 *     would decrypt;
 *  3. when the reference `web-push` package is installed, the pipeline
 *     is cross-validated against it: keys from OUR generator must be
 *     accepted by the reference, and the reference's encrypted body
 *     must open with OUR decryptor. */

import assert from "node:assert/strict";
import http from "node:http";
import https from "node:https";
import crypto from "node:crypto";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const sender = await import("../supabase/functions/nasim-push/send.mjs");
const { sendPush, encryptPayload, buildVapidAuthorization } = sender;

async function test(name, fn) {
  try {
    await fn();
    console.log(`  ✓ ${name}`);
  } catch (error) {
    console.error(`  ✗ ${name}`);
    throw error;
  }
}

/* ---- reference implementation (dev-only dependency) ---- */

function loadWebPush() {
  try {
    const require2 = createRequire(new URL("./push-e2e/package.json", import.meta.url));
    return require2("web-push");
  } catch {
    return null;
  }
}
const webPush = loadWebPush();
const HAS_REFERENCE = webPush !== null;
console.log(HAS_REFERENCE
  ? "  (reference web-push loaded — cross-validation enabled)"
  : "  (web-push not installed — cross-validation SKIPPED; npm install --prefix scripts/push-e2e)");

/* ---- receiver-side RFC 8291 decryptor, written from the RFC ---- */

function decryptAes128gcm(body, receiverEcdh, authSecret) {
  const salt = body.subarray(0, 16);
  const idlen = body[20];
  const ephemeralPub = body.subarray(21, 21 + idlen);
  const ciphertext = body.subarray(21 + idlen);

  // RFC 8291 §3.3 — two-stage derivation (mirrors the sender):
  const webpushInfo = Buffer.concat([
    Buffer.from("WebPush: info\0", "utf8"),
    Buffer.from(receiverEcdh.getPublicKey()), // receiver pub (65 B)
    Buffer.from(ephemeralPub),                // sender pub (65 B)
  ]);
  const ikm = Buffer.from(crypto.hkdfSync(
    "sha256",
    receiverEcdh.computeSecret(ephemeralPub),
    Buffer.from(authSecret),
    webpushInfo,
    32,
  ));
  const cek = Buffer.from(crypto.hkdfSync(
    "sha256", ikm, salt, Buffer.from("Content-Encoding: aes128gcm\0", "utf8"), 16,
  ));
  const nonce = Buffer.from(crypto.hkdfSync(
    "sha256", ikm, salt, Buffer.from("Content-Encoding: nonce\0", "utf8"), 12,
  ));

  const decipher = crypto.createDecipheriv("aes-128-gcm", cek, nonce);
  // No AAD (reference http_ece/web-push convention — verified against
  // real push services); node wants the GCM tag separated, while
  // WebCrypto and web-push append it to the ciphertext.
  decipher.setAuthTag(ciphertext.subarray(ciphertext.length - 16));
  const ctOnly = ciphertext.subarray(0, ciphertext.length - 16);
  const plaintext = Buffer.concat([decipher.update(ctOnly), decipher.final()]);

  // trailing structure: plaintext || 0x02 (final) || 0x00* padding
  const delimiter = plaintext.lastIndexOf(2);
  assert.equal(plaintext[delimiter], 2, "final-record delimiter missing");
  for (const pad of plaintext.subarray(delimiter + 1)) assert.equal(pad, 0, "padding must be zeros");
  return plaintext.subarray(0, delimiter);
}

/* ---- local stand-in for a real push service ---- */

function selfSigned() {
  const dir = mkdtempSync(join(tmpdir(), "nasim-push-"));
  try {
    // Do not rely on a machine-wide openssl.cnf (often absent on Windows).
    const config = join(dir, "openssl.cnf");
    writeFileSync(config, "[req]\ndistinguished_name=dn\n[dn]\n");
    execFileSync("openssl", ["req", "-config", config, "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
      "-keyout", join(dir, "key.pem"), "-out", join(dir, "cert.pem"), "-days", "1",
      "-nodes", "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1"], { stdio: "ignore" });
    return { key: readFileSync(join(dir, "key.pem")), cert: readFileSync(join(dir, "cert.pem")) };
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function startEndpointServer(useTls) {
  const captures = [];
  let statusForNext = 200;
  const handler = (req, res) => {
    const chunks = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      captures.push({ headers: req.headers, body: Buffer.concat(chunks) });
      res.writeHead(statusForNext);
      res.end(statusForNext === 200 ? "" : "gone");
    });
  };
  const tls = useTls ? selfSigned() : null;
  const server = tls ? https.createServer(tls, handler) : http.createServer(handler);
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => {
    resolve({
      captures,
      port: server.address().port,
      agent: tls ? new https.Agent({ ca: tls.cert }) : undefined,
      protocol: useTls ? "https" : "http",
      setStatus(status) { statusForNext = status; },
      close: () => new Promise((done) => server.close(done)),
    });
  }));
}

function freshReceiver() {
  const ecdh = crypto.createECDH("prime256v1");
  ecdh.generateKeys();
  return {
    ecdh,
    p256dh: ecdh.getPublicKey().toString("base64url"),
    auth: crypto.randomBytes(16).toString("base64url"),
  };
}

function generatedVapidKeys() {
  // keys from OUR generator — validates its format against the reference
  const lines = execFileSync(process.execPath, [fileURLToPath(new URL("./generate_vapid_keys.mjs", import.meta.url))])
    .toString().trim().split("\n");
  const get = (name) => lines.find((l) => l.startsWith(name)).split("=")[1];
  return {
    publicKey: get("VAPID_PUBLIC_KEY"),
    privateKey: get("VAPID_PRIVATE_KEY"),
    subject: "mailto:nasim-test@example.com",
  };
}

const FA_BRIEF = "شیراز: صاف، دمای ۲۸°، شاخص هوا ۶۰ (متوسط)\nهوا برای گروه\u200cهای حساس ناسالم است.";

/* ---- 1. full round trip through OUR sender ---- */
await test("our sender → local endpoint → our decryptor opens the payload", async () => {
  const endpoint = await startEndpointServer();
  const receiver = freshReceiver();
  const vapid = generatedVapidKeys();
  const result = await sendPush({
    endpoint: `http://127.0.0.1:${endpoint.port}/push/abc`,
    keys: { p256dh: receiver.p256dh, auth: receiver.auth },
  }, FA_BRIEF, vapid);
  assert.equal(result.status, 200);

  assert.equal(endpoint.captures.length, 1);
  const cap = endpoint.captures[0];
  assert.equal(cap.headers["content-encoding"], "aes128gcm");
  assert.equal(cap.headers["content-type"], "application/octet-stream");
  assert.equal(cap.headers.ttl, "604800");
  const decrypted = decryptAes128gcm(cap.body, receiver.ecdh, Buffer.from(receiver.auth, "base64url"));
  assert.equal(decrypted.toString("utf8"), FA_BRIEF);
  await endpoint.close();
});

/* ---- 2. VAPID JWT: structure + ES256 signature verified independently ---- */
await test("VAPID authorization is a verifiable ES256 JWT", async () => {
  const vapid = generatedVapidKeys();
  const endpointUrl = "https://fcm.googleapis.com/fcm/send/xyz";
  const header = await buildVapidAuthorization(endpointUrl, vapid, 1_700_000_000_000);
  assert.ok(header.startsWith("vapid t="));
  assert.ok(header.includes(`, k=${vapid.publicKey}`));
  const token = header.slice("vapid t=".length, header.indexOf(","));
  const [h, p, s] = token.split(".");
  assert.deepEqual(JSON.parse(Buffer.from(h, "base64url")), { typ: "JWT", alg: "ES256" });
  const claims = JSON.parse(Buffer.from(p, "base64url"));
  assert.equal(claims.aud, "https://fcm.googleapis.com");
  assert.equal(claims.sub, "mailto:nasim-test@example.com");
  assert.equal(claims.exp, Math.floor(1_700_000_000_000 / 1000) + 12 * 3600);

  const sig64 = Buffer.from(s, "base64url");
  assert.equal(sig64.length, 64, "ES256 signature is raw r||s");
  // x/y come from the 65-byte key: 0x04||x(32)||y(32)
  const pubBytes = Buffer.from(vapid.publicKey, "base64url");
  assert.equal(pubBytes.length, 65);
  const keyObject = crypto.createPublicKey({
    key: {
      kty: "EC", crv: "P-256",
      x: pubBytes.subarray(1, 33).toString("base64url"),
      y: pubBytes.subarray(33, 65).toString("base64url"),
    },
    format: "jwk",
  });
  assert.equal(
    crypto.verify("sha256", Buffer.from(`${h}.${p}`), { key: keyObject, dsaEncoding: "ieee-p1363" }, sig64),
    true,
    "JWT signature must verify with the VAPID public key",
  );
});

/* ---- 3. rejected inputs fail loudly, never send garbage ---- */
await test("bad VAPID subject / truncated p256dh are rejected", async () => {
  await assert.rejects(
    () => buildVapidAuthorization("https://x.example/p", { publicKey: "a".repeat(86), privateKey: "b".repeat(43), subject: "https://not-mailto" }),
    /mailto/,
  );
  const vapid = generatedVapidKeys();
  await assert.rejects(
    // 40 bytes is not a valid P-256 point — importKey must refuse
    () => sendPush({ endpoint: "https://x.example/p", keys: { p256dh: vapid.publicKey.slice(0, 40), auth: "c".repeat(22) } }, "سلام", vapid),
    (error) => error.name === "DataError" || /point|key/i.test(String(error)),
  );
});

/* ---- 4. dead subscription statuses pass through for the caller ---- */
await test("410 from the endpoint is surfaced (function deletes the row)", async () => {
  const endpoint = await startEndpointServer();
  const receiver = freshReceiver();
  const vapid = generatedVapidKeys();
  endpoint.setStatus(410);
  const result = await sendPush({
    endpoint: `http://127.0.0.1:${endpoint.port}/push/dead`,
    keys: { p256dh: receiver.p256dh, auth: receiver.auth },
  }, "سلام", vapid);
  assert.deepEqual(result, { ok: false, status: 410 });
  await endpoint.close();
});

/* ---- 5. cross-validation against the reference implementation ---- */
if (HAS_REFERENCE) {
  await test("reference web-push accepts OUR generated keys and our decryptor opens ITS body", async () => {
    const endpoint = await startEndpointServer(true);
    const receiver = freshReceiver();
    const vapid = generatedVapidKeys();
    const result = await webPush.sendNotification(
      {
        endpoint: `${endpoint.protocol}://127.0.0.1:${endpoint.port}/push/ref`,
        keys: { p256dh: receiver.p256dh, auth: receiver.auth },
      },
      FA_BRIEF,
      { agent: endpoint.agent, vapidDetails: { subject: vapid.subject, publicKey: vapid.publicKey, privateKey: vapid.privateKey } },
    );
    assert.equal(result.statusCode, 200);
    assert.equal(endpoint.captures.length, 1);
    const decrypted = decryptAes128gcm(
      endpoint.captures[0].body,
      receiver.ecdh,
      Buffer.from(receiver.auth, "base64url"),
    );
    assert.equal(decrypted.toString("utf8"), FA_BRIEF);
    await endpoint.close();
  });

  await test("reference encryption and our encryption produce decryptable bodies for the same receiver", async () => {
    const endpoint = await startEndpointServer(true);
    const receiver = freshReceiver();
    const vapid = generatedVapidKeys();
    const subscription = {
      endpoint: `${endpoint.protocol}://127.0.0.1:${endpoint.port}/push/both`,
      keys: { p256dh: receiver.p256dh, auth: receiver.auth },
    };
    await webPush.sendNotification(subscription, FA_BRIEF, {
      agent: endpoint.agent,
      vapidDetails: { subject: vapid.subject, publicKey: vapid.publicKey, privateKey: vapid.privateKey },
    });
    // Trust only this fixture's certificate, not every certificate in the process.
    await sendPush(subscription, FA_BRIEF, vapid, (url, init) => new Promise((resolve, reject) => {
      const request = https.request(url, { ...init, agent: endpoint.agent }, (response) => {
        response.resume();
        resolve(new Response(null, { status: response.statusCode }));
      });
      request.on("error", reject);
      request.end(init.body);
    }));
    assert.equal(endpoint.captures.length, 2);
    for (const cap of endpoint.captures) {
      const decrypted = decryptAes128gcm(cap.body, receiver.ecdh, Buffer.from(receiver.auth, "base64url"));
      assert.equal(decrypted.toString("utf8"), FA_BRIEF);
    }
    // both bodies follow the aes128gcm header shape with a 65-byte key id
    for (const cap of endpoint.captures) {
      assert.equal(cap.body[20], 65);
      assert.equal(cap.body.subarray(21, 22)[0], 4); // uncompressed point
    }
    await endpoint.close();
  });
}

console.log("\nAll push-sender tests passed.");
