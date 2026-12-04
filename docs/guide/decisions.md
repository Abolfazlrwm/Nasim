# Decisions

The decision engine answers the questions people actually ask in the
morning — «الان ورزش بکنم؟»، «چی بپوشم؟»، «کدوم شهر بهتره؟» — with a
transparent rule base and Persian reasons you can inspect. It never
calls the network itself; you feed it a `WeatherForecast`.

## should_i / what_to_wear

```python
from nasim.decision import Activity, should_i, what_to_wear

rec = should_i(forecast, Activity.OUTDOOR_EXERCISE)
print(rec.verdict.label_fa)  # «بله» / «با احتیاط» / «نه»
print(rec.reasons_fa)  # transparent Persian reasons

print(what_to_wear(forecast))  # list[str] of clothing suggestions
```

Verdicts are three-level on purpose: a binary yes/no hides the cases
where conditions are merely tolerable. Activities: `outdoor_exercise`,
`picnic`, `laundry_drying`, `window_opening`, `car_wash`.

## compare_cities (v0.5.0)

```python
from nasim.decision.compare import compare_cities, format_comparison_fa

comparison = compare_cities(
    "تهران",
    "شیراز",
    cities=cities_repo,
    weather=weather_provider,
    air=aqi_provider,
)
print(comparison.better_city_fa)  # winner name or tie text
print(format_comparison_fa(comparison))  # compact Persian summary
```

Both sides get current conditions, US-EPA AQI and a decision verdict;
temperature and AQI deltas are computed with sign conventions
documented on the model (`positive = city a warmer / more polluted`).
Same-city comparisons are rejected with a Persian error.

## Where it runs

- Core: the functions above.
- MCP server: the `should_i`, `what_to_wear` and `compare_cities`
  tools ([details](../mcp.md)).
- The daily brief composes a verdict into the morning card
  ([brief](brief.md)).
