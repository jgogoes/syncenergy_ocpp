"""Tell the user about automations and scripts that still use the old domain.

After a move from "ocpp" (or the early "sync_energy_ocpp" builds), entity IDs
stay the same, but actions and the authorization event change name. An
automation that still calls "ocpp.set_charge_rate" just stops working, with
nothing on screen. This module finds such automations and scripts and lists
them in Settings > Repairs. It only reads their configuration; it never
changes it.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_CALL_SERVICE, EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, Event, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later

from .const import DOMAIN
from .enums import HAChargerServices
from .legacy import LEGACY_DOMAINS

_LOGGER = logging.getLogger(__name__)

ISSUE_ID = "old_actions_in_use"
MIGRATION_URL = "https://github.com/jgogoes/syncenergy_ocpp/blob/main/MIGRATION.md"
# Wait for a reload to finish before looking again.
RECHECK_DELAY = 5

# "ocpp.set_charge_rate" and the like. The look-behind stops a match inside
# a longer name such as "syncenergy_ocpp.set_charge_rate".
_OLD_ACTION = re.compile(
    r"(?<![\w.])(?:{domains})\.(?:{services})\b".format(
        domains="|".join(re.escape(domain) for domain in LEGACY_DOMAINS),
        services="|".join(re.escape(service.value) for service in HAChargerServices),
    )
)
_OLD_EVENTS = tuple(f'"{domain}_authorization"' for domain in LEGACY_DOMAINS)


def uses_old_names(config: Any) -> bool:
    """Return True if a stored automation or script config uses an old name."""
    text = json.dumps(config, default=str)
    return bool(_OLD_ACTION.search(text)) or any(event in text for event in _OLD_EVENTS)


@callback
def async_find_old_users(hass: HomeAssistant) -> list[str]:
    """Return the automations and scripts that use an old action or event."""
    found: list[str] = []
    for domain in ("automation", "script"):
        component = hass.data.get(domain)
        for entity in getattr(component, "entities", ()):
            raw_config = getattr(entity, "raw_config", None)
            if raw_config and uses_old_names(raw_config):
                name = entity.name
                found.append(
                    f"{name} ({entity.entity_id})" if name else entity.entity_id
                )
    return sorted(found)


@callback
def async_check_old_users(hass: HomeAssistant) -> None:
    """Show the Repairs issue while old names are in use, else remove it."""
    try:
        found = async_find_old_users(hass)
    except Exception:  # noqa: BLE001 - a check must never break setup
        _LOGGER.debug("Could not check automations for old actions", exc_info=True)
        return
    if not found:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_ID)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_ID,
        is_fixable=False,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        learn_more_url=MIGRATION_URL,
        translation_key=ISSUE_ID,
        translation_placeholders={
            "items": "\n".join(f"- {item}" for item in found),
            "domain": DOMAIN,
        },
    )


@callback
def async_setup_old_action_check(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Check now (or once Home Assistant has started), and after reloads."""

    @callback
    def _check(_now: Any = None) -> None:
        async_check_old_users(hass)

    @callback
    def _on_started(_event: Event) -> None:
        _check()

    if hass.state is CoreState.running:
        _check()
    else:
        entry.async_on_unload(
            hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _on_started)
        )

    @callback
    def _is_reload(event_data: dict[str, Any]) -> bool:
        return (
            event_data.get("domain") in ("automation", "script")
            and event_data.get("service") == "reload"
        )

    @callback
    def _on_reload(_event: Event) -> None:
        async_call_later(hass, RECHECK_DELAY, _check)

    entry.async_on_unload(
        hass.bus.async_listen(EVENT_CALL_SERVICE, _on_reload, event_filter=_is_reload)
    )
