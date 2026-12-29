# pylint: disable=protected-access,redefined-outer-name
"""Global fixtures for integration."""

# Fixtures allow you to replace functions with a Mock object. You can perform
# many options via the Mock to reflect a particular behavior from the original
# function that you want to see without going through the function's actual logic.
# Fixtures can either be passed into tests as parameters, or if autouse=True, they
# will automatically be used across all tests.
#
# Fixtures that are defined in conftest.py are available across all tests. You can also
# define fixtures within a particular test file to scope them locally.
#
import asyncio
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from aiohttp import ClientSession
from homeassistant import bootstrap, loader
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.gismeteo import GismeteoApiClient

from . import load_fixture


@pytest.fixture
async def hass(tmp_path, monkeypatch):
    """Start an isolated Home Assistant using the installed Core."""
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    instance = HomeAssistant(str(tmp_path))
    instance.config.skip_pip = True
    loader.async_setup(instance)
    try:
        assert await bootstrap.async_from_config_dict({}, instance) is instance
        await instance.async_start()
        async with ClientSession() as session:
            with patch(
                "custom_components.gismeteo.async_get_clientsession",
                return_value=session,
            ):
                yield instance
    finally:
        for entry in instance.config_entries.async_entries("gismeteo"):
            if entry.state is ConfigEntryState.LOADED:
                await instance.config_entries.async_unload(entry.entry_id)
        await instance.async_stop(force=True)


# This fixture is used to prevent HomeAssistant from attempting to create and dismiss persistent
# notifications. These calls would fail without this fixture since the persistent_notification
# integration is never loaded during a test.
@pytest.fixture(name="skip_notifications", autouse=True)
def skip_notifications_fixture():
    """Skip notification calls."""
    with (
        patch("homeassistant.components.persistent_notification.async_create"),
        patch("homeassistant.components.persistent_notification.async_dismiss"),
    ):
        yield


@pytest.fixture
def gismeteo_api():
    """Make mock Gismeteo API client."""
    location_data = load_fixture("location.xml")
    forecast_data = load_fixture("forecast.xml")
    forecast_parsed_data = load_fixture("forecast_parsed.html")

    # pylint: disable=unused-argument
    def mock_data(*args, **kwargs):
        return (
            location_data
            if "/cities/" in args[0]
            else (
                forecast_data
                if "/forecast/" in args[0]
                else forecast_parsed_data
            )
        )

    with (
        patch.object(GismeteoApiClient, "_async_get_data", side_effect=mock_data),
        patch.object(
            dt_util,
            "now",
            return_value=dt_util.parse_datetime("2021-02-21T16:16:00+03:00"),
        ),
    ):
        yield


# This fixture, when used, will result in calls to async_get_data to return None. To have the call
# return a value, we would add the `return_value=<VALUE_TO_RETURN>` parameter to the patch call.
@pytest.fixture(name="bypass_get_data")
def bypass_get_data_fixture():
    """Skip calls to get data from API."""
    with patch.object(GismeteoApiClient, "async_update"):
        yield


# In this fixture, we are forcing calls to async_get_data to raise an Exception. This is useful
# for exception handling.
@pytest.fixture(name="error_on_get_data")
def error_get_data_fixture():
    """Simulate error when retrieving data from API."""
    with patch.object(
        GismeteoApiClient, "async_update", side_effect=asyncio.TimeoutError
    ):
        yield


class AsyncMock(MagicMock):
    """Async version of Mock class."""

    # pylint: disable=useless-super-delegation,invalid-overridden-method
    async def __call__(self, *args, **kwargs):
        """Call class methods."""
        return super().__call__(*args, **kwargs)
