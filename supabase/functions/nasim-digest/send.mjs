// NASIM weekly digest — the Resend email sender (one fetch, no SDK).
//
// Free-tier honesty: the RESEND_API_KEY belongs to the user's own
// Resend account; without it nothing is sent and the handler reports
// an honest summary. A non-2xx is surfaced as {ok:false, status} —
// the caller records the failure instead of pretending.

export const RESEND_URL = "https://api.resend.com/emails";

export async function sendDigestEmail({
  fetchImpl,
  apiKey,
  from,
  to,
  subject,
  html,
  text,
}) {
  if (!apiKey) {
    return { ok: false, error: "no_api_key" };
  }
  const f = fetchImpl ?? fetch;
  const response = await f(RESEND_URL, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ from, to, subject, html, text }),
  });
  if (!response.ok) {
    return { ok: false, status: response.status, error: `resend HTTP ${response.status}` };
  }
  const payload = await response.json().catch(() => ({}));
  return { ok: true, id: payload.id ?? null };
}
