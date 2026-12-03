# ADR 0003 — US EPA scale for AQI, honestly labeled

- Status: accepted
- Date: 2026-12-03
- Scope: air quality

## Context

Iran has no single official public AQI feed we can rely on for all cities.
Open-Meteo exposes `us_aqi` computed on the US EPA scale from a
chemistry-transport model. There are other scales (European AQI, Iranian
station-based indices).

## Decision

- Use the **US EPA AQI scale** (0–500, six categories) as NASIM's primary
  index — it matches what our provider computes, it is widely understood,
  and category boundaries are stable public constants.
- Category names ship in Persian (خوب، متوسط، ناسالم برای گروه‌های حساس،
  ناسالم، بسیار ناسالم، خطرناک) with EPA palette colors.
- Every output carries a **"برآورد مدل"** (model estimate) note: these are
  not ground-station readings and must never be presented as such.
- Group-specific advice (children, elderly, respiratory/heart patients,
  healthy adults) is original NASIM wording, general public guidance, with
  an explicit "not medical advice" disclaimer (v0.2.0).

## Consequences

- Adding a local/station-based provider later only means new provider code;
  categories and advice remain reusable.
- If an Iranian-scale feed appears and matters to users, a mapping layer can
  be added without touching models (new ADR then).
