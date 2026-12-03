"""Rule-based Persian decision engine: ``should_i`` and ``what_to_wear``.

Transparent threshold rules over the typed weather models — no ML, no
hidden state, every verdict comes with its reasons. Thresholds are
heuristic everyday defaults chosen for Iran's climate and are meant to
be tuned in the open (tests pin the current behavior).
"""

from __future__ import annotations

from nasim.decision.models import Activity, Recommendation, Verdict
from nasim.weather.models import WeatherCondition, WeatherForecast

_WET_CONDITIONS = {
    WeatherCondition.DRIZZLE,
    WeatherCondition.FREEZING_DRIZZLE,
    WeatherCondition.RAIN,
    WeatherCondition.FREEZING_RAIN,
    WeatherCondition.SNOW,
    WeatherCondition.SNOW_GRAINS,
    WeatherCondition.RAIN_SHOWERS,
    WeatherCondition.SNOW_SHOWERS,
    WeatherCondition.THUNDERSTORM,
    WeatherCondition.THUNDERSTORM_HAIL,
}

_STORM_CONDITIONS = {
    WeatherCondition.THUNDERSTORM,
    WeatherCondition.THUNDERSTORM_HAIL,
    WeatherCondition.FREEZING_RAIN,
    WeatherCondition.FREEZING_DRIZZLE,
}


def should_i(forecast: WeatherForecast, activity: Activity) -> Recommendation:
    """Verdict for one activity, based on current weather + today's forecast."""
    current = forecast.current
    today = forecast.daily[0] if forecast.daily else None

    wet_now = current.condition in _WET_CONDITIONS or current.precipitation_mm > 0.0
    storm_now = current.condition in _STORM_CONDITIONS
    precip_today = today.precipitation_sum_mm if today else 0.0
    pop_today = today.precipitation_probability_pct if today else None
    temp = current.temperature_c
    feels = current.apparent_temperature_c
    wind = current.wind_kmh
    humidity = current.humidity_pct
    cloud = current.cloud_cover_pct if current.cloud_cover_pct is not None else 0.0
    condition = current.condition

    if activity is Activity.OUTDOOR_EXERCISE:
        return _exercise(wet_now, storm_now, precip_today, pop_today, feels, temp, wind)
    if activity is Activity.PICNIC:
        return _picnic(wet_now, storm_now, precip_today, pop_today, temp, wind)
    if activity is Activity.LAUNDRY_DRYING:
        return _laundry(wet_now, precip_today, pop_today, humidity, cloud)
    if activity is Activity.WINDOW_OPENING:
        return _window(wet_now, storm_now, temp, wind)
    if activity is Activity.CAR_WASH:
        return _carwash(precip_today, pop_today)
    raise ValueError(f"unknown activity: {activity}")  # pragma: no cover


def _recommend(
    activity: Activity, reasons: list[str], *, hard: bool
) -> Recommendation:
    verdict = Verdict.NO if hard else (Verdict.CAUTION if reasons else Verdict.YES)
    return Recommendation(activity=activity, verdict=verdict, reasons_fa=reasons)


def _exercise(
    wet_now: bool,
    storm_now: bool,
    precip_today: float,
    pop_today: float | None,
    feels: float,
    temp: float,
    wind: float,
) -> Recommendation:
    reasons: list[str] = []
    hard = False
    if wet_now:
        hard = True
        reasons.append("الان بارش دارد؛ ورزش بیرون معنی ندارد")
    elif precip_today >= 0.5:
        reasons.append("در ادامه‌ی امروز باران/رگبار می‌آید")
    if storm_now:
        hard = True
        reasons.append("رعد و برق یا باران یخ‌زده خطر جدی دارد")
    if feels <= -5:
        hard = True
        reasons.append("دمای احساسی زیر ۵- درجه است؛ خطر یخ‌زدگی جدی است")
    elif feels <= 0:
        reasons.append("هوا برای فعالیت شدید خیلی سرد است")
    if feels >= 35:
        hard = True
        reasons.append("خطر گرمازدگی در فعالیت شدید جدی است")
    elif temp >= 32:
        reasons.append("هوا گرم است؛ ورزش شدید را به ساعات خنک‌تر موکول کنید")
    if wind >= 40:
        reasons.append("باد شدید است")
    if pop_today is not None and pop_today >= 60 and not reasons:
        reasons.append("احتمال بارش امروز بالاست")
    return _recommend(Activity.OUTDOOR_EXERCISE, reasons, hard=hard)


def _picnic(
    wet_now: bool,
    storm_now: bool,
    precip_today: float,
    pop_today: float | None,
    temp: float,
    wind: float,
) -> Recommendation:
    reasons: list[str] = []
    hard = False
    if wet_now:
        hard = True
        reasons.append("الان بارش دارد؛ پیک‌نیک بیرون معنی ندارد")
    elif precip_today >= 1.0:
        reasons.append("امروز باران یا رگبار می‌بارد")
    if storm_now:
        hard = True
        reasons.append("رعد و برق یا باران یخ‌زده برای پیک‌نیک خطر دارد")
    if temp < 10:
        reasons.append("هوا برای نشستن بیرون سرد است")
    if temp > 34:
        reasons.append("هوا برای پیک‌نیک خیلی گرم است")
    if wind >= 45:
        reasons.append("باد شدید وسایل پیک‌نیک را اذیت می‌کند")
    if pop_today is not None and 30 <= pop_today < 60 and not reasons:
        reasons.append("احتمال بارش متوسط است؛ چتر یا مکان سرپوشیده تدارک ببینید")
    return _recommend(Activity.PICNIC, reasons, hard=hard)


def _laundry(
    wet_now: bool,
    precip_today: float,
    pop_today: float | None,
    humidity: float,
    cloud: float,
) -> Recommendation:
    reasons: list[str] = []
    hard = False
    if wet_now or precip_today >= 1.0 or (pop_today is not None and pop_today >= 70):
        reasons.append("لباس‌ها با بارش امروز خیس می‌شوند")
        hard = True
    elif pop_today is not None and pop_today >= 50:
        reasons.append("خطر بارش امروز هست؛ لباس‌ها را بیرون رها نکنید")
    if humidity >= 75:
        reasons.append("رطوبت هوا بالاست؛ لباس‌ها دیر خشک می‌شوند")
    elif cloud >= 80:
        reasons.append("آسمان کاملاً ابری است؛ خشک شدن کند می‌شود")
    return _recommend(Activity.LAUNDRY_DRYING, reasons, hard=hard)


def _window(
    wet_now: bool,
    storm_now: bool,
    temp: float,
    wind: float,
) -> Recommendation:
    reasons: list[str] = []
    hard = False
    if wet_now:
        reasons.append("بارش دارد؛ پنجره‌ها باز نماند")
    if storm_now:
        hard = True
        reasons.append("رعد و برق یا باران یخ‌زده؛ پنجره‌ها را ببندید")
    if temp <= 0:
        hard = True
        reasons.append("هوا زیر صفر است")
    elif temp <= 5:
        reasons.append("هوا خیلی سرد است")
    if temp >= 35:
        reasons.append("هوا خیلی گرم است؛ هوای بیرون خنک‌تر از داخل نیست")
    if wind >= 45:
        reasons.append("باد خیلی شدید است")
    elif 25 <= wind < 45 and not reasons:
        reasons.append("باد نسبتاً شدید است؛ پنجره‌های بادخور را موقتاً ببندید")
    return _recommend(Activity.WINDOW_OPENING, reasons, hard=hard)


def _carwash(precip_today: float, pop_today: float | None) -> Recommendation:
    reasons: list[str] = []
    hard = False
    if precip_today >= 1.0 or (pop_today is not None and pop_today >= 50):
        reasons.append("امروز احتمال باران زیاد است؛ ماشین دوباره کثیف می‌شود")
    elif pop_today is not None and 30 <= pop_today < 50:
        reasons.append("احتمال بارش کم‌ولی‌محتمل؛ ساعت کم‌بارش را انتخاب کنید")
    if precip_today >= 2.0 or (pop_today is not None and pop_today >= 70):
        hard = True
    return _recommend(Activity.CAR_WASH, reasons, hard=hard)


def what_to_wear(forecast: WeatherForecast) -> list[str]:
    """Persian clothing suggestions from the current conditions + today."""
    current = forecast.current
    today = forecast.daily[0] if forecast.daily else None
    feels = current.apparent_temperature_c
    wind = current.wind_kmh
    uv = today.uv_index_max if today else None
    wet = current.condition in _WET_CONDITIONS or (
        today is not None
        and (today.precipitation_sum_mm > 0.0 or (today.precipitation_probability_pct or 0) >= 50)
    )

    suggestions: list[str] = []
    if feels >= 30:
        suggestions.append("لباس نخی و روشن بپوشید؛ کلاه و عینک آفتابی فراموش نشود")
    elif feels >= 20:
        suggestions.append("لباس سبک و راحت مناسب است")
    elif feels >= 10:
        suggestions.append("یک لایه‌ی گرم مثل کاپشن یا بافت همراه داشته باشید")
    elif feels >= 0:
        suggestions.append("پالتو یا لباس گرم بپوشید")
    else:
        suggestions.append("سرما جدی است؛ پالتو ضخیم، دستکش و شالگردن لازم است")
    if wet:
        suggestions.append("چتر یا بارانی همراه ببرید")
    if wind >= 25:
        suggestions.append("بادگیر بپوشید؛ باد سرما را بیشتر حس می‌کند")
    if uv is not None and uv >= 7:
        suggestions.append("ضدآفتاب بزنید و تا جای ممکن در سایه بمانید")
    return suggestions
