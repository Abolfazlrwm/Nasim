#!/usr/bin/env node
/* Generate a VAPID key pair for your NASIM push setup (RFC 8292) —
 * dependency-free (node:crypto only), format-compatible with the
 * reference `web-push` implementation (cross-checked by
 * scripts/test_push_sender.mjs).
 *
 *   node scripts/generate_vapid_keys.mjs
 *
 * Output:
 *   VAPID_PUBLIC_KEY  → paste into the PWA (push card) — public-safe
 *   VAPID_PRIVATE_KEY → `supabase secrets set` on YOUR project only;
 *                        never put it in any browser or repository.
 * Generate once per Supabase project; regenerate = all devices must
 * re-subscribe. */

import { generateKeyPairSync } from "node:crypto";

const { publicKey, privateKey } = generateKeyPairSync("ec", { namedCurve: "P-256" });
const jwk = publicKey.export({ format: "jwk" });
const privJwk = privateKey.export({ format: "jwk" });

const b64u = (buf) => Buffer.from(buf).toString("base64url");
// Uncompressed EC point: 0x04 || x(32) || y(32) — the 65-byte form every
// push service expects as the application server key.
const pubRaw = Buffer.concat([
  Buffer.from([0x04]),
  Buffer.from(jwk.x, "base64url"),
  Buffer.from(jwk.y, "base64url"),
]);
const privRaw = Buffer.from(privJwk.d, "base64url");

console.log("VAPID_PUBLIC_KEY=" + b64u(pubRaw));
console.log("VAPID_PRIVATE_KEY=" + b64u(privRaw));
console.log("# subject (برای `supabase secrets set VAPID_SUBJECT=…`): mailto:your@email");
