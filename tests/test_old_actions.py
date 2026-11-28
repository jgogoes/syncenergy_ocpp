"""Repairs notice for automations and scripts that still use the old names."""

from datetime import timedelta

import pytest
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.syncenergy_ocpp.const import DOMAIN
from custom_components.syncenergy_ocpp.old_actions import (
    ISSUE_ID,
    RECHECK_DELAY,
    async_check_old_users,
    async_setup_old_action_check,
    uses_old_names,
)


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        ({"action": "ocpp.set_charge_rate"}, True),
        ({"service": "ocpp.configure"}, True),
        ({"action": "sync_energy_ocpp.get_configuration"}, True),
        ({"trigger": "event", "event_type": "ocpp_authorization"}, True),
        ({"trigger": "event", "event_type": "sync_energy_ocpp_authorization"}, True),
        # The new names are fine.
        ({"action": "syncenergy_ocpp.set_charge_rate"}, False),
        ({"trigger": "event", "event_type": "syncenergy_ocpp_authorization"}, False),
        # Entity IDs did not change, and other text that only looks alike.
        ({"entity_id": "sensor.ocpp_status"}, False),
        ({"url": "http://ocpp.example.com/set_charge_rate"}, False),
        ({"alias": "OCPP - Push Vendor Config Changes"}, False),
        ({"action": "ocpp.not_a_real_action"}, False),
    ],
)
def test_uses_old_names(config, expected):
    """Only real old actions and the old event count."""
    assert uses_old_names(config) is expected


def _automation(alias, action):
    return {
        "alias": alias,
        "id": alias.lower().replace(" ", "_"),
        "triggers": [{"trigger": "event", "event_type": "test_event"}],
        "actions": [{"action": action, "data": {"devid": "charger"}}],
    }


def _issue(hass):
    return ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_ID)


async def test_lists_only_the_old_automations_and_scripts(hass):
    """The notice names what still uses the old names, and nothing else."""
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                _automation("Old push", "ocpp.configure"),
                _automation("New push", f"{DOMAIN}.configure"),
            ]
        },
    )
    assert await async_setup_component(
        hass,
        "script",
        {
            "script": {
                "old_refresh": {
                    "alias": "Old refresh",
                    "sequence": [{"action": "ocpp.get_configuration"}],
                },
                "unrelated": {"sequence": [{"delay": 1}]},
            }
        },
    )
    await hass.async_block_till_done()

    async_check_old_users(hass)

    issue = _issue(hass)
    assert issue is not None
    assert issue.severity == ir.IssueSeverity.WARNING
    assert issue.learn_more_url.endswith("MIGRATION.md")
    items = issue.translation_placeholders["items"].splitlines()
    assert items == [
        "- Old push (automation.old_push)",
        "- Old refresh (script.old_refresh)",
    ]


async def test_no_old_names_means_no_notice(hass):
    """Nothing to fix: no notice, and an old notice is removed."""
    assert await async_setup_component(
        hass, "automation", {"automation": [_automation("New", f"{DOMAIN}.reset")]}
    )
    await hass.async_block_till_done()
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_ID,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_ID,
    )

    async_check_old_users(hass)

    assert _issue(hass) is None


async def test_without_automations_or_scripts_loaded(hass):
    """A setup without those components must not fail."""
    async_check_old_users(hass)
    assert _issue(hass) is None


async def test_notice_goes_away_after_the_automation_is_fixed(hass):
    """Saving an automation reloads it; the check runs again after that."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    assert await async_setup_component(
        hass, "automation", {"automation": [_automation("Old", "ocpp.reset")]}
    )
    await hass.async_block_till_done()

    async_setup_old_action_check(hass, entry)
    assert _issue(hass) is not None

    # The user fixes it. The editor saves, and automation.reload runs.
    hass.data["automation"].get_entity("automation.old").raw_config["actions"][0][
        "action"
    ] = f"{DOMAIN}.reset"
    hass.bus.async_fire(
        EVENT_CALL_SERVICE, {"domain": "automation", "service": "reload"}
    )
    await hass.async_block_till_done()
    assert _issue(hass) is not None  # not before the reload has had time

    async_fire_time_changed(
        hass, dt_util.utcnow() + timedelta(seconds=RECHECK_DELAY + 1)
    )
    await hass.async_block_till_done()
    assert _issue(hass) is None
