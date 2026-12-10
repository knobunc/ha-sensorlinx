"""Tests for SensorLinx weather platform."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import CONF_DATA, get_device


async def test_weather_entity_created(hass, setup_integration):
    """Weather entity is created for building with weather data."""
    state = hass.states.get("weather.home_eco_controller_weather")
    assert state is not None


async def test_weather_current_conditions(hass, setup_integration):
    """Weather entity reflects current conditions from building data."""
    state = hass.states.get("weather.home_eco_controller_weather")
    assert state is not None
    # weatherId 802 → "cloudy"
    assert state.state == "cloudy"
    # Temperature 72°F → ~22.2°C (HA converts to metric in tests)
    assert float(state.attributes["temperature"]) == pytest.approx(22.2, abs=0.5)
    assert state.attributes["humidity"] == 55
    assert state.attributes["wind_bearing"] == 180


async def test_weather_forecast_hourly(hass, setup_integration):
    """Weather entity provides hourly forecast."""
    state = hass.states.get("weather.home_eco_controller_weather")
    assert state is not None

    forecast = await hass.services.async_call(
        "weather",
        "get_forecasts",
        {"entity_id": "weather.home_eco_controller_weather", "type": "hourly"},
        blocking=True,
        return_response=True,
    )
    fc = forecast["weather.home_eco_controller_weather"]["forecast"]
    assert len(fc) == 1
    assert fc[0]["condition"] == "cloudy"


async def test_weather_not_created_without_data(
    hass, mock_sensorlinx, enable_custom_integrations
):
    """No weather entity when building has no weather data."""
    _, client = mock_sensorlinx
    client.get_buildings.return_value = [{"id": "bld-1", "name": "Home"}]

    entry = MockConfigEntry(domain="sensorlinx", data=CONF_DATA, entry_id="test_no_wx")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get("weather.home_eco_controller_weather") is None


async def test_weather_unavailable_when_data_removed(
    hass, setup_integration, mock_sensorlinx
):
    """Weather entity becomes unavailable when weather data disappears."""
    _, client = mock_sensorlinx
    entry, coordinator = setup_integration

    client.get_buildings.return_value = [{"id": "bld-1", "name": "Home"}]
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get("weather.home_eco_controller_weather")
    assert state is not None
    assert state.state == "unavailable"


async def test_weather_device_info_matches_other_entities(hass, setup_integration):
    """Weather must register the device with full details, not just identifiers.

    Platforms set up concurrently; if weather registered the device first with
    identifiers only, the device would get no name or area.
    """
    from homeassistant.helpers import entity_registry as er

    ent_reg = er.async_get(hass)
    weather = hass.data["entity_components"]["weather"].get_entity(
        "weather.home_eco_controller_weather"
    )
    demand = hass.data["entity_components"]["sensor"].get_entity(
        "sensor.home_eco_controller_demand"
    )
    assert weather is not None and demand is not None
    assert weather.device_info == demand.device_info

    weather_entry = ent_reg.async_get("weather.home_eco_controller_weather")
    device = get_device(hass, "ABC123")
    assert weather_entry is not None and device is not None
    assert weather_entry.device_id == device.id
    assert device.name == "ECO Controller"
    assert device.area_id is not None
