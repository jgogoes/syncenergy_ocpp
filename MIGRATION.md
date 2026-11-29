# Moving to `syncenergy_ocpp` (version 2.0.0)

From version 2.0.0 this integration uses the domain `syncenergy_ocpp`
instead of `ocpp`. This page moves your setup across. It works the same way
for this project before 2.0.0 and for upstream
[lbbrhzn/ocpp](https://github.com/lbbrhzn/ocpp).

## Why the change

- **To be listed in the Home Assistant Marketplace.** The Marketplace lists
  only one integration per domain, and upstream already uses `ocpp`. With a
  domain of its own, this integration can be listed, so you can find and
  update it there without adding a custom repository.
- **To run next to upstream.** With its own domain it no longer clashes with
  [lbbrhzn/ocpp](https://github.com/lbbrhzn/ocpp).
- **The new features come only with the new domain.** Sync chargers are
  detected by themselves with no file edits, the Sync controls appear only
  where your charger supports them, diagnostics leave out your charger's id
  and serial number, and Settings → Repairs points out automations that
  still use the old action names.
- **The old integration stops here.** Version 1.2.0 is the last release of
  the old `ocpp` version. New fixes and features go into this one.

## What carries over

The guided import was tested in the Home Assistant test environment
(Home Assistant 2026.10), and on a real Home Assistant 2026.11.3 with a
Sync Energy EVSC7S, where all entity IDs, history and long-term energy
statistics carried over. The direct move from version 1.1.1 to 2.0.0 was
also tested on a fresh Home Assistant 2026.11.3 with a simulated Sync
charger, with the same result. What carries over:

- Your central system and charger settings
- Your devices, and the entity IDs of your entities, including IDs you
  renamed yourself
- Recorder history and long-term statistics, because both are stored
  against the entity ID
- Areas, labels and names you gave devices and entities stay on the same
  registry entries
- Which entities you exposed to voice assistants

## What you must change yourself

- **Actions (services)** move to the new domain. For example,
  `ocpp.set_charge_rate` becomes `syncenergy_ocpp.set_charge_rate`.
  Update your automations and scripts.
- **The authorization event** is now `syncenergy_ocpp_authorization`
  (was `ocpp_authorization`).
- **Other tools** that call Home Assistant actions by name (for example
  Node-RED flows) need the same change.
- **evcc** needs no change if it uses its Home Assistant charger template:
  that template uses only entity IDs
  ([evcc docs](https://docs.evcc.io/en/chargers/home-assistant-charger)), and
  entity IDs do not change.

After the move, **Settings → Repairs** lists every automation and script
that still uses an old action or the old event. The message goes away when
none are left. It only reads your automations; it never changes them.

## Steps

Version 2.0.0 lives in a new repository,
[jgogoes/syncenergy_ocpp](https://github.com/jgogoes/syncenergy_ocpp).
You install it next to the old integration and keep the old one until the
new one works. The old integration is only removed at the end.

The two integrations use the same websocket port, so they must never run at
the same time. Do the steps in this order.

1. **Back up Home Assistant.** Settings → System → Backups.
2. **Update the old integration** to its latest version (1.2.0), and
   restart. The import accepts only a setup saved by a current version.
3. **Install the new integration.** In the Marketplace (or HACS), add the
   repository `https://github.com/jgogoes/syncenergy_ocpp` as a custom
   repository of type **Integration** (not needed once it is listed in the
   Marketplace), then download **OCPP for Sync Energy chargers**. Do not add
   it in Devices & services yet.
4. **Check the configuration, then restart Home Assistant.** For example
   with `ha core check` before the restart.
5. **Disable the old integration.** Settings → Devices & services → OCPP →
   three dots → **Disable**. This stops it and frees the port. Its settings,
   devices and entities stay stored.
6. **Add the new integration.** Settings → Devices & services → Add
   integration → **OCPP for Sync Energy chargers**. It finds the disabled
   setup and offers **Import the old settings**. Leave it on and submit.
   - If the old integration is still enabled, the setup stops and asks you
     to disable it first.
7. **Check that the charger reconnects.** The port and path are unchanged,
   so nothing changes on the charger.
8. **Update your automations** (see above). Settings → Repairs lists the
   ones that still use the old names.
9. **Remove the old setup.**
   - Settings → Devices & services → OCPP → three dots → **Delete** the
     disabled entry. Your moved devices and entities stay with the new
     integration.
   - In the Marketplace, open **OCPP - BG Sync EV** and remove it.
   - Optional: in the Marketplace's three-dot menu → **Custom
     repositories**, remove `https://github.com/jgogoes/hass_ocpp_bg_sync_ev`.
   - Check the configuration and restart Home Assistant once more. The old
     code stays loaded until the next restart.

Do not use the Marketplace's **Delete and uninstall** on the old
integration before step 6: it deletes the old setup, and then there is
nothing left to import.

## If something goes wrong

- To go back at any point after step 6, restore the backup from step 1.
  Do not just delete the new entry: the import moved the devices and
  entities to it, so deleting it deletes them.
- Please report problems in the
  [issue tracker](https://github.com/jgogoes/syncenergy_ocpp/issues),
  with the diagnostics file (device page → three dots → **Download
  diagnostics**).
