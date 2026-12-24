# Changelog

All notable changes to this integration. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [2.4.0] — 2026-12-24

The saved configuration is migrated once, at the first start. Entity IDs, history, statistics and settings are kept.
**There is no way back without a backup**: version 2.3.3 cannot load a migrated entry. Back up Home Assistant first.

### Added

- **Several pumps**: entity unique IDs now start with the ID of their config entry, so a second pump gets its own
  entities instead of colliding with the first one.

### Changed

- **IP address, power switch and grid sensor are changed in one place**: **⋮ > Reconfigure**. They are no longer in
  the options form, which keeps the regulation settings. The values in use are kept.
- **One request at a time**: a command waits for the status read in progress instead of reaching the pump's small web
  server at the same time.

### Fixed

- **Values that are not finite numbers** (`nan`, `inf`): one of them in the power reading corrupted the energy counter
  for good, even after a restart, and one in the speed preset or in the grid sensor made the poll fail. They are now
  read as unknown.
- **Oversized number in the pump's answer**: reported as an unreadable answer instead of an unexpected error.

### Tooling & project

- GitHub Actions pinned to a commit instead of a tag, which can be moved; the checkout no longer keeps the token.
- The "reconfiguration successful" message comes from Home Assistant (2026.10+).
- Config flow tests check the unique ID, and that each form can be completed after an error.
- README: what the pump's lack of authentication means for your network.

## [2.3.3] — 2026-11-20

### Fixed

- **Grid meter in kW**: a grid-power sensor reporting in kW (or MW) is converted to watts. An export of 2 kW was
  read as 2 W, so the solar mode barely moved the pump. A sensor with a unit that is not a power unit is still read
  as watts, with one warning in the log.
- **Options without bounds**: the options form now refuses the setpoint, dead band and steps outside the limits of
  their number entities (a negative step, for example, inverted the regulation). A value saved earlier outside these
  limits is brought back within them the next time the options are saved.
- **Uptime after an outage**: once a pump that stopped answering is back, the uptime counts from its recovery
  instead of including the hours it could not be read.
- **Saving options while the pump is off**: the options are saved without contacting the pump unless the host
  changes, so a setpoint can be changed while the pump boots or is unplugged.
- **Two speed changes at once**: a manual speed change sent while the solar mode was changing the speed reached
  the pump too, despite the minimum interval between speed changes. Only the first one is sent now.
- **IPv6 address**: a pump configured with an IPv6 address can be reached (it was always "cannot connect").
- **Log flood from the grid sensor**: a missing or stale grid-power sensor is logged once, then once when the solar
  mode resumes, instead of a warning at every poll.
- **Same pump twice**: reconfiguring an entry, or changing its address in the options, to the address of another
  configured pump is refused.

### Changed

- Internal clean-up, no change for users: connection settings and option defaults read in one place, one method to
  change a setting, enums for the control mode and pump commands, and tests that go through Home Assistant.
- README (English and French) rewritten: how the solar mode works, with a chart computed from the regulator code,
  My Home Assistant buttons, automation examples.
- Issue forms (bug report with diagnostics, feature request) and Dependabot for GitHub Actions and the uv lock file.
- Workflows: read-only token, hassfest and HACS validation no longer run twice on pull requests.
- License: MIT, in a single `LICENSE` file (the PolyForm Noncommercial text and the duplicate `LICENCE` file are gone).

## [2.3.2] — 2026-10-24

### Fixed

- **Error logged at every restart and every pump start**: a pump that does not answer is no longer an error while its smart plug is off, unknown or unavailable (as an MQTT plug is for a while after a restart), nor during the 3 minutes after the plug turns on while the pump joins Wi-Fi. It is still reported with the plug on for longer, with no plug configured, or when the plug entity disappears.

## [2.3.1] — 2026-10-24

### Fixed

- **Error logged at every restart**: right after a restart the smart plug's state stays unknown for a minute or two, also after the integration is set up. A powered-off pump no longer logs an error during that time. An unavailable plug still reports a silent pump.

## [2.3.0] — 2026-10-24

Requires **Home Assistant 2026.10** or later (Python 3.14).

### Fixed

- **Pump powered off at startup**: right after a Home Assistant restart the smart plug's state stays unknown for a minute or two (or its entity does not exist yet). A pump that does not answer then no longer fails the setup or marks the integration as needing attention. Once running, a silent pump is reported as unavailable as before.
- **Log flood**: an unreachable pump is logged once when it stops answering and once when it answers again, instead of an error at every poll.
- **Speed change refused silently**: a speed change sent within the minimum interval now shows an error saying when to retry, instead of being dropped. Automations that set the speed twice within the interval now get that error.
- **Pump address in errors**: error messages no longer contain the pump IP.

### Added

- **Diagnostics download** (pump address removed).
- **Entity pickers** in the setup, reconfigure and options forms: the power switch field lists switches and the grid field lists power sensors (`device_class: power`). A grid sensor without that device class, or a non-switch power entity, can no longer be picked; an already saved one keeps working.
- **Field descriptions** in every form.

### Changed

- Translated error messages; icons moved to `icons.json` (same icons).
- Sensors no longer limit parallel updates; the device info is built once.

### Tooling & project

- Minimum Home Assistant 2026.10.0 in `hacs.json`, Python >= 3.14.2, lock refreshed (tests on Home Assistant 2026.10.2).
- `mypy --strict` with Home Assistant core's settings in CI and `mise run typecheck`; schemas use `probatio`; `@override` everywhere.
- 100 % test coverage per module; `quality_scale.yaml` tracks every Integration Quality Scale rule.
- README: data updates, supported devices, known limitations, troubleshooting, removal.

## [2.2.0] — 2026-10-20

### Fixed

- **Phantom energy**: the energy sensor no longer bills the whole downtime at the current power after a switch-off or a failed poll (12 h off at 1000 W used to add 12 kWh).
- **Reconfigure ignored**: a host saved once through the options flow no longer shadows later reconfigurations; the unique ID now follows the host, and the form shows the values actually in use. Reconfigure no longer uses `async_update_reload_and_abort`, which stops working in Home Assistant 2026.12.
- **Solar regulation**: a rejected speed command is logged and retried on the next poll instead of failing the whole poll; a failed command no longer arms the 60 s speed-change throttle.
- **Steady grid power**: freshness is judged on `last_reported`, so a stable export reported with the same value no longer suspends regulation after 60 s.
- **Local settings while the pump is off**: the control-mode select and the regulation numbers stay available (Home Assistant silently drops service calls on unavailable entities).
- **Options shown at once**: values saved through the options flow appear immediately on the number entities.
- **Clearing optional fields**: the external switch and grid entities can now be removed in the options and reconfigure flows.
- **Robust responses**: JSON that is not an object, or an undecodable body, is treated as "no data" instead of crashing the poll.
- **Host input**: spaces around the host are stripped.

### Changed

- **Faster commands**: run/stop and number commands no longer block the service call for 2 s; the pump is re-read once it has settled (debounced refresh).
- **One read at setup** instead of three.
- **Immediate reaction to the power switch**: the integration refreshes as soon as the external switch changes state.
- **Entity categories**: regulation numbers are `config` entities and uptime is `diagnostic` (they leave auto-generated dashboards; manual dashboards are unaffected).

### Tooling & project

- CI actions and Python 3.14 pinned, `hassfest` workflow file name fixed, tests run against Home Assistant 2026.10.2, `mise.toml` tasks (`install`, `lint`, `fmt`, `test`), stale `requirements*.txt` / `Pipfile.lock` removed.

## [2.1.3] — 2026-10-20

### Fixed

- **Powered-off pump no longer blocks setup or configuration**: when the external power switch (`switch_entity`) is explicitly `off`, the integration no longer contacts the pump during setup or in the config, reconfigure and options flows. Previously, a pump switched off at its plug (e.g. during winter) left the config entry in an endless "Cannot reach pump during setup" retry loop, and options could not be saved (`cannot_connect`). Entities stay unavailable while the switch is off, exactly as during polling, and the pump is contacted again on the first poll after the switch turns `on`. An `unknown`/`unavailable` switch still counts as on.

## [2.1.2] — 2026-08-07

### Changed

- **Flow rate in L/min**: the flow sensor now declares `suggested_unit_of_measurement = L/min`, so Home Assistant converts the pump's native gal/min reading to litres per minute out of the box (metric-friendly). Existing installs can switch the unit from the entity settings.

## [2.1.1] — 2026-08-05

### Fixed

- **Timeout log message**: the "request timed out" error log now reports the actually configured timeout (`self._timeout.total`) instead of the hard-coded `DEFAULT_TIMEOUT` constant. Previously, raising the timeout via the "Request timeout" entity still logged "timed out after 5s", which was misleading precisely when diagnosing slow-pump network issues.

## [2.1.0] — 2026-06-06

### Features

- **Configurable request timeout**: new `number` entity "Request timeout" (1–30 s, default 5 s), adjustable at runtime like the polling interval. The pump's embedded CGI server is slow/flaky over the LAN, so the default timeout is raised from 2 s to 5 s to reduce false `timed out`. Both the polling interval and the timeout are adjustable from the UI so the pump is not overloaded.

### Tooling & project

- **Migrated to `uv` + `ruff`**: `pyproject.toml` (PEP 621) replaces `Pipfile`; `ruff` (lint + format) replaces `black` + `isort`; `pytest` config moved into `pyproject` (`pytest.ini` removed); `uv.lock` committed. Dev/CI tooling only — no impact on the HA runtime.
- **GitHub Actions CI**: `ruff check` + `ruff format --check` + `pytest` (via `uv`), in addition to `hassfest` and HACS validation.
- **License**: [PolyForm Noncommercial 1.0.0](LICENSE) (personal / non-commercial use).

### Bug fixes

- **`api.py` — invalid JSON**: `json.JSONDecodeError` is now caught (non-JSON response, error HTML, empty body) and returns `{}` instead of raising an unhandled exception that stopped polling.
- **`api.py` — URL injection**: the command key is encoded (`urllib.parse.quote`) before being inserted into the URL; the value is forced to `int`.
- **`api.py` — information leak**: the pump IP no longer appears in `ERROR` logs (moved to `DEBUG`).
- **`coordinator.py` — spurious reload**: adjusting a local `number` parameter (setpoint, dead band, steps, RPM, interval) no longer reloads the whole integration. The `update_listener` only reloads on a connection change (IP / switch / grid entity). Cumulated energy and uptime are no longer reset on every adjustment.
- **`coordinator.py` / `number.py` — solar invariants**: `rpm_min_solar` ≤ `rpm_max_solar` **and** `dead_band_lower` ≤ `dead_band_upper` are guaranteed; the setters auto-clamp the value (previously only the config flow validated the dead band).
- **`__init__.py` — race-free reload listener**: the reload decision compares connection settings (IP / switch / grid entity) instead of a flag, removing a race window; a value changed via the options form now applies live (no reload).
- **`config_flow.py` — `grid_power_entity` loss**: the options form falls back to `entry.data` (like the switch), avoiding wiping the grid entity when editing options.
- **`sensor.py`**: a failed energy restore is logged (`warning`) instead of being silently swallowed.
- **`RunningStatus`**: normalized via `str()`, so detection works whether the pump returns `"1"` or `1`.
- **Options flow**: a `switch_entity`/`grid_power_entity` set to `None` no longer breaks the options form.

### Technical improvements

- **`PumpStatus` DTO** (`models.py`): the pump data is converted once into a typed object; no more scattered `float(...)` / string comparisons across entities.
- **`SolarRegulator` + `SolarControllerConfig`** (`solar.py`): the P-controller is extracted from the coordinator into a pure, testable unit (SRP).
- **`NumberEntityDescription` / `SensorEntityDescription`**: the `number` and `sensor` entities use the idiomatic HA pattern (dataclass); the three parallel structures in `number.py` are merged into a single source of truth (DRY).
- **`GRID_POWER_STALENESS_SECONDS` constant**: the grid-entity staleness threshold is no longer a magic number.
- **`config_flow.py`**: IP / hostname format validation (`invalid_host`) before the connection test, across all three flows (initial, reconfigure, options).
- **`coordinator` typed** `DataUpdateCoordinator[PumpStatus]`.
- Removed `utils.py` (no longer needed).
- **Tests**: 43 pytest tests (solar regulator, API + error cases, energy/uptime, reconfigure, RPM & dead-band invariants, `RunningStatus` normalization, configurable timeout). The orphaned `enable_maintenance` test was removed.
- `Pipfile`: removed `re` (stdlib module, not a package) and `pydantic` (unused); explicit test dependencies.

---

## [2.0.1] — 2026-05-02

### Bug fixes

- **Entities grayed out when pump is powered off**: when the external switch turns OFF, entities now become `unavailable` (grayed out) instead of showing zero values with an orange warning icon. A new `pump_switch_off` flag on the coordinator is checked in the `available` property of all entities.

---

## [2.0.0] — 2026-04-17

### Features

#### Quality & architecture (HA Quality Scale Bronze/Silver/Gold)
- **Single device in HA**: all entities grouped under a single "Emaux SPV150" device
- **Long-term statistics**: `CurrentWatts` and `CurrentGPM` use `SensorStateClass.MEASUREMENT`
- **Reconfigure without removal**: a "Reconfigure" button to change IP/switch without reinstalling
- **Editable options**: IP, switch, polling interval and solar parameters via "Configure"
- **Connection test**: the pump is pinged before the configuration is validated
- **Duplicate protection**: the same IP cannot be added twice
- **Device classes**: `SensorDeviceClass.POWER` on watts, `SensorDeviceClass.VOLUME_FLOW_RATE` on GPM
- **Translations**: `strings.json` + `translations/en.json`

#### Monitoring
- **Cumulated energy** (`sensor.energy`): accumulated kWh, `SensorStateClass.TOTAL_INCREASING`, compatible with the Energy dashboard
- **Uptime** (`sensor.uptime`): hours since the last start
- **Configurable polling interval**: 5 / 15 / 30 / 60 seconds (default: 30 s)

#### Speed control — protection and sequencing
- **Configurable throttle** (`speed_change_interval`): minimum interval between two speed changes (default: 60 s)
- **Priming on physical start**: on power-on via the external switch (OFF→ON), wait for priming to finish (default: 120 s) before enabling solar regulation. In all other cases, regulation applies immediately.

#### Solar mode — P-controller with dead band
- **Mode selector** (`select.control_mode`): `Off` / `Manual` / `Solar` — **persisted across restarts**
- **Configurable grid-power entity**: accepts any HA entity
- **Proportional (P) controller** centred on a configurable setpoint:
  - `error = |grid_power - setpoint|`
  - `step = min(step_max, max(10, int(error)))` — proportional to the delta, capped
  - Below the lower bound → speed up
  - Above the upper bound → speed down
  - Inside the dead band → no change
- **Stale-data protection**: if the grid-power entity has not changed for more than 60 s, regulation is suspended
- **Full persistence**: mode, setpoint, dead band and steps survive restarts
- **UI-adjustable parameters** (`number` entities, direct input):
  - Setpoint (W) — default: 0 W
  - Dead-band lower bound (W) — default: 0 W
  - Dead-band upper bound (W) — default: 100 W
  - Max step up (RPM) — default: 300 RPM
  - Max step down (RPM) — default: 30 RPM
  - Min solar speed (RPM) — default: 1400 RPM
  - Max solar speed (RPM) — default: 3000 RPM

### Technical improvements
- `entry.runtime_data` replaces `hass.data[DOMAIN]`
- `PumpBaseEntity`: shared base class (`DeviceInfo`, `available`, `has_entity_name`)
- `PARALLEL_UPDATES = 1` on all platforms
- `UpdateFailed` when the pump stops responding (entities → `unavailable`, automatic recovery on the next poll)
- `async_config_entry_first_refresh` at startup
- Options flow: persisted keys (mode, solar parameters) are preserved when updating options
- HTTP timeout applied to every request (shared HA session)
- `ConfigEntryNotReady` in `_async_setup` for automatic retry if the pump is offline at boot
- Energy accumulated only when `RunningStatus == 1`
- `NumberMode.BOX` on all input parameters (no slider)
- `restore_energy()` public method on the coordinator

### Bug fixes
- `api.py`: timeout ignored on the shared HA session → now passed on every request
- `coordinator.py`: `UpdateFailed` → `ConfigEntryNotReady` in `_async_setup`
- `coordinator.py`: energy accumulated before the `running` check → fixed
- `coordinator.py`: a falsy `switch_entity=""` fell back to `entry.data` → key-existence check
- `coordinator.py`: an empty response did not raise an error → `UpdateFailed`
- `switch.py`: no refresh after `turn_on` / `turn_off`
- Options flow: saving overwrote the persisted control mode
- Priming: spurious trigger on every configuration reload
- Absolute imports → relative imports
- f-string logs → `%s` format

---

## [1.0.0] — 2025-04-14

- Initial commit: monitoring and control of the Emaux SPV150 pump
- Entities: `CurrentWatts`, `CurrentGPM` (sensors), `CurrentSpeed`, `SpeedSelected` (numbers), `RunningStatus` (switch)
- Polling every 5 seconds via HTTP CGI
- Support for an external switch entity to pause polling
- Config flow UI
- HACS-compatible

[Unreleased]: https://github.com/0jety0/emaux_spv150/compare/v2.4.0...HEAD
[2.4.0]: https://github.com/0jety0/emaux_spv150/compare/v2.3.3...v2.4.0
[2.3.3]: https://github.com/0jety0/emaux_spv150/compare/v2.3.2...v2.3.3
[2.3.2]: https://github.com/0jety0/emaux_spv150/compare/v2.3.1...v2.3.2
[2.3.1]: https://github.com/0jety0/emaux_spv150/compare/v2.3.0...v2.3.1
[2.3.0]: https://github.com/0jety0/emaux_spv150/compare/v2.2.0...v2.3.0
[2.2.0]: https://github.com/0jety0/emaux_spv150/compare/v2.1.3...v2.2.0
[2.1.3]: https://github.com/0jety0/emaux_spv150/compare/v2.1.2...v2.1.3
[2.1.2]: https://github.com/0jety0/emaux_spv150/compare/v2.1.1...v2.1.2
[2.1.1]: https://github.com/0jety0/emaux_spv150/compare/v2.1.0...v2.1.1
[2.1.0]: https://github.com/0jety0/emaux_spv150/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/0jety0/emaux_spv150/releases/tag/v2.0.0
[1.0.0]: https://github.com/0jety0/emaux_spv150/releases/tag/1.0.0
