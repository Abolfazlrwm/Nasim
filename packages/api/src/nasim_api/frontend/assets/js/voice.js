/* nasim voice input (v1.5.0) — the Web Speech API behind one honest wrapper.
 *
 * Browser-native SpeechRecognition with lang="fa-IR"; no audio leaves
 * through NASIM (the browser may proxy audio to its own speech
 * service — that is the platform's deal, noted in the chat docs). If
 * the browser has no SpeechRecognition, callers get
 * `supported === false` and hide the mic — never a fake button.
 *
 * Same no-build-step idiom as sync.js: a global for the app, a CJS
 * export for the plain-node contract tests (scripts/test_voice.mjs).
 * The pure event→text mappings are exported separately so the tests
 * can pin them without any speech runtime.
 */
(function (global) {
  "use strict";

  /** Which SpeechRecognition constructor this browser offers (or null). */
  function speechRecognitionClass(scope) {
    scope = scope || global;
    return scope.SpeechRecognition || scope.webkitSpeechRecognition || null;
  }

  /**
   * Pull the finished words out of a SpeechRecognition event: only
   * results marked `isFinal` count, the latest one wins (recognition
   * restarts append, we want the last utterance).
   */
  function finalTranscriptFromEvent(event) {
    if (!event || !event.results) return "";
    var transcript = "";
    for (var index = 0; index < event.results.length; index += 1) {
      var result = event.results[index];
      if (result && result.isFinal && result[0] && result[0].transcript) {
        transcript = result[0].transcript.trim();
      }
    }
    return transcript;
  }

  /**
   * Pull the still-being-spoken words (for the live preview): the
   * latest non-final result wins — each results[i] is a separate
   * segment, and the freshest one is what the user sees typed.
   */
  function interimTranscriptFromEvent(event) {
    if (!event || !event.results) return "";
    var transcript = "";
    for (var index = 0; index < event.results.length; index += 1) {
      var result = event.results[index];
      if (result && !result.isFinal && result[0] && result[0].transcript) {
        transcript = result[0].transcript.trim();
      }
    }
    return transcript;
  }

  /**
   * Create a recognizer handle: `{ supported, start, stop }`.
   * `options.Recognition` (constructor) and `options.scope` are the
   * test seams; production passes nothing and we auto-detect.
   */
  function createVoiceInput(options) {
    options = options || {};
    var lang = options.lang || "fa-IR";
    var RecognitionClass = options.Recognition || speechRecognitionClass(options.scope);
    var active = null;

    return {
      supported: Boolean(RecognitionClass),
      lang: lang,

      start: function (handlers) {
        handlers = handlers || {};
        var onPartial = handlers.onPartial || function () {};
        var onFinal = handlers.onFinal || function () {};
        var onEnd = handlers.onEnd || function () {};
        var onError = handlers.onError || function () {};
        if (!RecognitionClass) {
          onError({ code: "unsupported", message_fa: "مرورگر شما تشخیص گفتار ندارد." });
          return;
        }
        if (active) return; // already listening — one mic at a time
        var recognition = new RecognitionClass();
        recognition.lang = lang;
        recognition.interimResults = true;
        recognition.maxAlternatives = 1;
        recognition.onresult = function (event) {
          var partial = interimTranscriptFromEvent(event);
          if (partial) onPartial(partial);
          var final = finalTranscriptFromEvent(event);
          if (final) onFinal(final);
        };
        recognition.onerror = function (event) {
          onError({
            code: (event && event.error) || "error",
            message_fa: "گفتار شنیده نشد؛ دوباره تلاش کنید.",
          });
        };
        recognition.onend = function () {
          active = null;
          onEnd();
        };
        active = recognition;
        recognition.start();
      },

      stop: function () {
        if (active) {
          var recognition = active;
          active = null;
          recognition.stop();
        }
      },
    };
  }

  var NasimVoice = {
    speechRecognitionClass: speechRecognitionClass,
    finalTranscriptFromEvent: finalTranscriptFromEvent,
    interimTranscriptFromEvent: interimTranscriptFromEvent,
    createVoiceInput: createVoiceInput,
  };

  global.NasimVoice = NasimVoice;
  if (typeof module !== "undefined" && module.exports) module.exports = NasimVoice;
})(typeof window !== "undefined" ? window : globalThis);
