"""OpenWeather integration — all HTTP calls are mocked."""
from unittest.mock import patch

import pytest
import requests
from django.urls import reverse
from django.utils import timezone

from events.services import weather as weather_service

pytestmark = pytest.mark.django_db


class TestParser:
    def test_parses_closest_slot(self, sample_forecast):
        target = timezone.now() + timezone.timedelta(hours=1)
        result = weather_service._parse_weather(sample_forecast, target)
        assert result["temp"] == 12
        assert result["description"] == "light rain"

    def test_empty_list_raises(self):
        with pytest.raises(weather_service.WeatherServiceError):
            weather_service._parse_weather({"list": []}, timezone.now())


class TestFetch:
    def test_success(self, settings, sample_forecast):
        settings.OPENWEATHER_API_KEY = "test-key"

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return sample_forecast

        with patch("events.services.weather.requests.get", return_value=FakeResponse()):
            result = weather_service.fetch_weather(
                "City Park", timezone.now() + timezone.timedelta(hours=1)
            )
        assert result["description"] == "light rain"

    def test_timeout_raises(self, settings):
        settings.OPENWEATHER_API_KEY = "test-key"
        with patch("events.services.weather.requests.get",
                   side_effect=requests.exceptions.Timeout):
            with pytest.raises(weather_service.WeatherServiceError):
                weather_service.fetch_weather("City Park", timezone.now())


class TestCachedEntryPoint:
    def test_disabled_without_key(self, settings):
        settings.OPENWEATHER_API_KEY = ""
        with patch("events.services.weather.requests.get") as mock_get:
            assert weather_service.get_weather_cached("City Park", timezone.now()) is None
        mock_get.assert_not_called()

    def test_returns_none_on_failure(self, settings):
        settings.OPENWEATHER_API_KEY = "test-key"
        with patch("events.services.weather.fetch_weather",
                   side_effect=weather_service.WeatherServiceError("down")):
            assert weather_service.get_weather_cached("City Park", timezone.now()) is None


class TestWeatherOnDetailPage:
    def test_weather_rendered(self, client, event, settings):
        settings.OPENWEATHER_API_KEY = "test-key"
        parsed = {"temp": 13, "description": "light rain", "icon": "🌧️",
                  "humidity": 70, "wind": 3.2, "feels_like": 12}
        with patch("events.views.get_weather_cached", return_value=parsed):
            response = client.get(reverse("events:detail", kwargs={"pk": event.pk}))
        assert response.status_code == 200
        assert b"light rain" in response.content.lower()

    def test_hint_shown_when_no_key(self, client, event, settings):
        settings.OPENWEATHER_API_KEY = ""
        response = client.get(reverse("events:detail", kwargs={"pk": event.pk}))
        assert b"OpenWeather API key" in response.content
