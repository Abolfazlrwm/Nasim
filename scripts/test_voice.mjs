/* Functional tests for the voice-input glue (no framework, plain node):
 *   node scripts/test_voice.mjs
 * The Web Speech runtime is faked — we pin the pure event→text mapping
 * and the start/stop/unsupported contract of the wrapper. */

import assert from "node:assert/strict";
import NasimVoice from "../packages/api/src/nasim_api/frontend/assets/js/voice.js";

let passed = 0;
let failed = 0;

async function test(name, fn) {
  try {
    await fn();
    passed += 1;
    console.log(`  ✓ ${name}`);
  } catch (error) {
    failed += 1;
    console.log(`  ✗ ${name}\n    ${error.message}`);
  }
}

function recognitionEvent(results) {
  // shape used by the real API: results is an iterable-ish list with
  // isFinal flags and transcript at [0]
  return {
    results: results.map(([transcript, isFinal]) => ({
      isFinal,
      0: { transcript },
    })),
  };
}

/** Recording fake: captures config + handler calls. */
function fakeRecognitionClass() {
  const instances = [];
  class FakeRecognition {
    constructor() {
      instances.push(this);
      this.lang = null;
      this.interimResults = null;
      this.started = false;
      this.stopped = false;
    }
    start() {
      this.started = true;
    }
    stop() {
      this.stopped = true;
    }
  }
  FakeRecognition.instances = instances;
  return FakeRecognition;
}

await test("finalTranscriptFromEvent: only final results, latest wins", () => {
  const event = recognitionEvent([
    ["فردا", false],
    ["فردا هوا", false],
    ["فردا هوا بارانی", true],
    ["فردا هوا بارانی است و", false],
  ]);
  assert.equal(NasimVoice.finalTranscriptFromEvent(event), "فردا هوا بارانی");
});

await test("finalTranscriptFromEvent: no finals → empty string", () => {
  const event = recognitionEvent([["فردا", false], ["فردا هوا", false]]);
  assert.equal(NasimVoice.finalTranscriptFromEvent(event), "");
});

await test("interimTranscriptFromEvent: joins the non-final words", () => {
  const event = recognitionEvent([["فردا", false], ["فردا هوا", false], ["فردا هوا بارانی", true]]);
  assert.equal(NasimVoice.interimTranscriptFromEvent(event), "فردا هوا");
});

await test("createVoiceInput: unsupported browser → supported=false, honest error", () => {
  const voice = NasimVoice.createVoiceInput({ Recognition: null, scope: {} });
  assert.equal(voice.supported, false);
  let errored = null;
  voice.start({ onError: (error) => (errored = error) });
  assert.equal(errored.code, "unsupported");
  assert.match(errored.message_fa, /تشخیص گفتار ندارد/);
});

await test("createVoiceInput: start configures lang + interim results", () => {
  const Recognition = fakeRecognitionClass();
  const voice = NasimVoice.createVoiceInput({ Recognition });
  assert.equal(voice.supported, true);
  voice.start({ onPartial: () => {}, onFinal: () => {} });
  const instance = Recognition.instances[0];
  assert.equal(instance.lang, "fa-IR");
  assert.equal(instance.interimResults, true);
  assert.equal(instance.started, true);
});

await test("onresult fires onPartial then onFinal with mapped text", () => {
  const Recognition = fakeRecognitionClass();
  const voice = NasimVoice.createVoiceInput({ Recognition });
  const partials = [];
  const finals = [];
  voice.start({ onPartial: (t) => partials.push(t), onFinal: (t) => finals.push(t) });
  const instance = Recognition.instances[0];
  instance.onresult(
    recognitionEvent([
      ["فردا", false],
      ["فردا باران می‌آید", true],
    ]),
  );
  assert.deepEqual(partials, ["فردا"]);
  assert.deepEqual(finals, ["فردا باران می‌آید"]);
});

await test("stop stops the active recognizer; second start while listening is a no-op", () => {
  const Recognition = fakeRecognitionClass();
  const voice = NasimVoice.createVoiceInput({ Recognition });
  voice.start({});
  voice.start({}); // ignored — one mic at a time
  assert.equal(Recognition.instances.length, 1);
  voice.stop();
  assert.equal(Recognition.instances[0].stopped, true);
  voice.start({}); // after stop, a fresh recognizer
  assert.equal(Recognition.instances.length, 2);
});

await test("onend clears the active handle; onerror reports a Persian message", () => {
  const Recognition = fakeRecognitionClass();
  const voice = NasimVoice.createVoiceInput({ Recognition });
  let ended = false;
  let errored = null;
  voice.start({ onEnd: () => (ended = true), onError: (error) => (errored = error) });
  const instance = Recognition.instances[0];
  instance.onerror({ error: "not-allowed" });
  assert.equal(errored.code, "not-allowed");
  assert.match(errored.message_fa, /شنیده نشد/);
  instance.onend();
  assert.equal(ended, true);
  voice.start({}); // cleared handle → new recognizer allowed
  assert.equal(Recognition.instances.length, 2);
});

await test("custom lang is honored", () => {
  const Recognition = fakeRecognitionClass();
  const voice = NasimVoice.createVoiceInput({ Recognition, lang: "en-US" });
  assert.equal(voice.lang, "en-US");
  voice.start({});
  assert.equal(Recognition.instances[0].lang, "en-US");
});

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed === 0 ? 0 : 1);
