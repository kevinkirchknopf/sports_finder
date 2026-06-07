"""OpenWeather integration.

All HTTP access to OpenWeather lives here (never in views or models). The
public entry point is :func:`get_weather_cached`, which returns a small parsed
dict on success or ``None`` on any failure so callers can degrade gracefully.
"""

import logging

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

WEATHER_CACHE_TTL = 60 * 30  # 30 minutes


class WeatherServiceError(Exception):
    """Raised when the weather API is unavailable or returns unusable data."""


def fetch_weather(location: str, dt) -> dict:
    """Fetch and parse the forecast slot closest to ``dt`` for ``location``.

    Raises :class:`WeatherServiceError` on timeout, HTTP error, network error
    or malformed data.
    """
    try:
        response = requests.get(
            f"{settings.OPENWEATHER_BASE_URL}/forecast",
            params={
                "q": location,
                "appid": settings.OPENWEATHER_API_KEY,
                "units": "metric",
            },
            timeout=settings.OPENWEATHER_TIMEOUT,
        )
        response.raise_for_status()
        return _parse_weather(response.json(), dt)

    except requests.exceptions.Timeout:
        logger.warning("OpenWeather timeout for location=%s", location)
        raise WeatherServiceError("Weather service timed out.")
    except requests.exceptions.HTTPError as exc:
        status = getattr(exc.response, "status_code", "?")
        logger.error("OpenWeather HTTP error %s for location=%s", status, location)
        raise WeatherServiceError(f"Weather API error: {status}")
    except requests.exceptions.RequestException as exc:
        logger.error("OpenWeather request failed: %s", exc)
        raise WeatherServiceError("Could not reach weather service.")
    except (KeyError, ValueError, TypeError) as exc:
        logger.error("Weather response parse error: %s", exc)
        raise WeatherServiceError("Unexpected weather data format.")


def _parse_weather(data: dict, dt) -> dict:
    """Pick the forecast entry nearest to the target datetime and tidy it up."""
    slots = data.get("list", [])
    if not slots:
        raise WeatherServiceError("No forecast data returned.")

    target_ts = dt.timestamp()
    closest = min(slots, key=lambda slot: abs(slot["dt"] - target_ts))

    return {
        "temp": round(closest["main"]["temp"]),
        "feels_like": round(closest["main"]["feels_like"]),
        "humidity": closest["main"]["humidity"],
        "description": closest["weather"][0]["description"],
        "icon": _weather_emoji(closest["weather"][0]["id"]),
        "wind": closest["wind"]["speed"],
    }


def _weather_emoji(condition_id: int) -> str:
    """Map an OpenWeather condition code to a representative emoji."""
    if condition_id < 300:
        return "⛈️"
    if condition_id < 600:
        return "🌧️"
    if condition_id < 700:
        return "❄️"
    if condition_id < 800:
        return "🌫️"
    if condition_id == 800:
        return "☀️"
    if condition_id < 803:
        return "⛅"
    return "☁️"


def get_weather_cached(location: str, dt):
    """Cached, failure-tolerant wrapper around :func:`fetch_weather`.

    Returns the parsed dict, or ``None`` if no API key is configured or the
    lookup fails for any reason.
    """
    if not settings.OPENWEATHER_API_KEY:
        return None  # key not configured — weather is simply disabled

    date_str = dt.strftime("%Y%m%d%H")
    cache_key = f"weather:{location.lower().replace(' ', '_')}:{date_str}"

    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        data = fetch_weather(location, dt)
    except WeatherServiceError:
        return None

    cache.set(cache_key, data, WEATHER_CACHE_TTL)
    return data
