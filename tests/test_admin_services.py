"""Tests for admin-only domain services."""

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.syncenergy_ocpp.const import DOMAIN
from custom_components.syncenergy_ocpp.enums import HAChargerServices as csvcs
from tests.const import MOCK_CONFIG_DATA_1


ADMIN_ONLY_SERVICE_CALLS = [
    (
        csvcs.service_configure,
        {"devid": "no_such_charger", "ocpp_key": "HeartbeatInterval", "value": "60"},
        True,
    ),
    (
        csvcs.service_data_transfer,
        {
            "devid": "no_such_charger",
            "vendor_id": "test_vendor",
            "message_id": "test_message",
            "data": "test_data",
        },
        False,
    ),
    (
        csvcs.service_update_firmware,
        {
            "devid": "no_such_charger",
            "firmware_url": "https://example.com/firmware.bin",
        },
        False,
    ),
]


async def test_admin_only_services(
    hass: HomeAssistant,
    bypass_get_data: None,
    hass_admin_user,
    hass_read_only_user,
):
    """Only admins can call configure, data_transfer, and update_firmware."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG_DATA_1,
        entry_id="test_admin_services",
        title="test_admin_services",
        version=2,
        minor_version=0,
    )
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)

    for service, data, return_response in ADMIN_ONLY_SERVICE_CALLS:
        with pytest.raises(Unauthorized):
            await hass.services.async_call(
                DOMAIN,
                service,
                service_data=data,
                blocking=True,
                return_response=return_response,
                context=Context(user_id=hass_read_only_user.id),
            )

        with pytest.raises(HomeAssistantError) as err:
            await hass.services.async_call(
                DOMAIN,
                service,
                service_data=data,
                blocking=True,
                return_response=return_response,
                context=Context(user_id=hass_admin_user.id),
            )
        assert not isinstance(err.value, Unauthorized)

    assert await hass.config_entries.async_unload(config_entry.entry_id)


async def test_other_services_remain_open_to_non_admin(
    hass: HomeAssistant,
    bypass_get_data: None,
    hass_read_only_user,
):
    """Other actions remain callable by non-admin users."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data=MOCK_CONFIG_DATA_1,
        entry_id="test_open_services",
        title="test_open_services",
        version=2,
        minor_version=0,
    )
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)

    for service, data in (
        (csvcs.service_set_charge_rate, {"devid": "no_such_charger", "limit_amps": 16}),
        (csvcs.service_clear_profile, {"devid": "no_such_charger"}),
    ):
        with pytest.raises(HomeAssistantError) as err:
            await hass.services.async_call(
                DOMAIN,
                service,
                service_data=data,
                blocking=True,
                context=Context(user_id=hass_read_only_user.id),
            )
        assert not isinstance(err.value, Unauthorized)

    assert await hass.config_entries.async_unload(config_entry.entry_id)
