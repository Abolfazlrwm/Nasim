/* NASIM prefs helpers (v1.10.0) — the pure math behind the user's
 * display preferences, kept dependency-free so node can test it the
 * same way nasim-client.js is tested. app.js wires these into the
 * settings card; this file never touches the DOM. */

"use strict";

window.NasimPrefs = {
  /** °C → display value in the user's unit, rounded like the old cards. */
  formatTemp: function (celsius, unit) {
    const value = unit === "f" ? (celsius * 9) / 5 + 32 : celsius;
    return Math.round(value);
  },

  /** A °C difference → the same difference in the user's unit. */
  formatDelta: function (celsiusDelta, unit) {
    return unit === "f" ? (celsiusDelta * 9) / 5 : celsiusDelta;
  },

  /** °C/°F label for headings — never invented per-call. */
  unitLabel: function (unit) {
    return unit === "f" ? "°F" : "°C";
  },

  /** "system" resolves through the OS preference; explicit wins. */
  resolveTheme: function (pref, prefersDark) {
    if (pref === "dark" || pref === "light") return pref;
    return prefersDark ? "dark" : "light";
  },
};
