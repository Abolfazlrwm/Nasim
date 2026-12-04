# Weather & Air Quality

Both domains follow the same architecture: a small **Protocol** defines
the capability (`WeatherProvider`, `AirQualityProvider`), and the
bundled Open-Meteo implementation is free, key-less and TTL-cached —
600 s for weather, 1800 s for air quality.

## Weather

```python
from nasim.weather.open_meteo import OpenMeteoWeatherProvider

provider = OpenMeteoWeatherProvider()
forecast = provider.get_forecast(35.69439, 51.42151, days=3)

forecast.current.condition.label_fa  # «صاف»
forecast.current.temperature_c  # 12.0
forecast.daily[0].precipitation_probability_pct
```

WMO weather codes are mapped to Persian labels («باران سبک»، «برف»،
«مه»...). Up to 16 forecast days (`MAX_FORECAST_DAYS`), retries with
exponential backoff, and every fetch is logged-free — nothing about
your usage leaves the process (see [privacy](../privacy.md)).

## Air quality

```python
from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider

air = OpenMeteoAirQualityProvider().get_air_quality(35.69439, 51.42151)
print(air.aqi_us, air.category.label_fa, air.category.color_hex)
print(air.dominant_pollutant.label_fa, air.pollutants_ug_m3)
```

Categories follow the **US-EPA scale** (ADR 0003) with official palette
colors and Persian names, and the dominant pollutant is detected with
per-pollutant sub-indices. `air.model_estimate` is always `True` for
Open-Meteo — it is a chemistry-transport model, not a station.

## Advice for sensitive groups

```python
from nasim.aqi import SensitiveGroup, get_advice

advice = get_advice(air.category, SensitiveGroup.RESPIRATORY)
print(advice.title_fa, advice.actions_fa, advice.disclaimer_fa)
```

Advice is group-aware (children, elderly, respiratory and heart
patients), always carries the «توصیه‌ی پزشکی نیست» disclaimer, and is
pure offline logic — testable without any network.
