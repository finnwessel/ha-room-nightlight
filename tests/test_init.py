"""Home Assistant tests: config flow and a night in the kitchen."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.room_nightlight.const import (
    CONF_BUTTON_IEEE,
    CONF_LIGHT,
    CONF_LIGHTS,
    CONF_NAME,
    CONF_NIGHT_ENTITY,
    CONF_OCCUPANCY,
    CONF_QUIET,
    DOMAIN,
)

LIGHT = "light.kitchen_ambilight"
MOTION = "binary_sensor.kitchen_motion"
IEEE = "00:17:88:01:0e:d5:1f:ec"


def _states(hass: HomeAssistant) -> None:
    hass.states.async_set(LIGHT, "off", {"supported_color_modes": ["color_temp"]})
    hass.states.async_set(MOTION, "off", {"device_class": "occupancy"})
    hass.states.async_set("sun.sun", "below_horizon")


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kitchen",
        data={CONF_NAME: "Kitchen"},
        options={
            CONF_LIGHT: LIGHT,
            CONF_LIGHTS: [LIGHT],
            CONF_OCCUPANCY: [MOTION],
            CONF_BUTTON_IEEE: IEEE,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _mode_entity(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("select", DOMAIN, f"{entry.entry_id}_mode")
    assert entity_id is not None
    return entity_id


async def test_user_flow(hass: HomeAssistant) -> None:
    _states(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Kitchen", CONF_LIGHT: LIGHT, CONF_OCCUPANCY: [MOTION]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"][CONF_LIGHT] == LIGHT
    assert result["options"]["night_brightness"] == 10.0
    await hass.async_block_till_done()


async def test_user_flow_requires_sensor(hass: HomeAssistant) -> None:
    _states(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "Kitchen", CONF_LIGHT: LIGHT, CONF_OCCUPANCY: []}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_OCCUPANCY: "no_occupancy"}


async def test_night_in_the_kitchen(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _states(hass)
    turn_on = async_mock_service(hass, "light", "turn_on")
    turn_off = async_mock_service(hass, "light", "turn_off")
    entry = await _setup(hass)
    mode = _mode_entity(hass, entry)
    assert hass.states.get(mode).state == "off"

    # Motion at night → night light 10 % / 2000 K
    hass.states.async_set(MOTION, "on", {"device_class": "occupancy"})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "night"
    assert turn_on[-1].data["brightness"] == 26
    assert turn_on[-1].data["color_temp_kelvin"] == 2000

    # The light reports on (our own action) → stays night
    hass.states.async_set(LIGHT, "on", {"brightness": 26})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "night"

    # One minute without motion → off
    hass.states.async_set(MOTION, "off", {"device_class": "occupancy"})
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "off"
    assert turn_off[-1].data["entity_id"] == LIGHT
    hass.states.async_set(LIGHT, "off")
    await hass.async_block_till_done()

    # Button → manual with default normal state
    hass.bus.async_fire("zha_event", {"device_ieee": IEEE, "command": "off_press"})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "manual"
    assert turn_on[-1].data["brightness"] == 255

    # Switched off in the app → off
    hass.states.async_set(LIGHT, "on", {"brightness": 255})
    await hass.async_block_till_done()
    hass.states.async_set(LIGHT, "off")
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "off"

    # Switched on in the app → manual, motion does nothing then
    hass.states.async_set(LIGHT, "on", {"brightness": 100})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "manual"

    # Selecting a mode runs it
    await hass.services.async_call(
        "select", "select_option", {"entity_id": mode, "option": "night"}, blocking=True
    )
    assert hass.states.get(mode).state == "night"


async def test_motion_switch_pauses_automation(hass: HomeAssistant) -> None:
    _states(hass)
    async_mock_service(hass, "light", "turn_on")
    entry = await _setup(hass)
    switch = er.async_get(hass).async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_motion")
    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    hass.states.async_set(MOTION, "on", {"device_class": "occupancy"})
    await hass.async_block_till_done()
    assert hass.states.get(_mode_entity(hass, entry)).state == "off"


async def test_evening_in_the_hallway(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Night switch decides the night: evening gets the auto level; dimming makes it manual."""
    _states(hass)
    hass.states.async_set("input_boolean.quiet_hours", "off")
    turn_on = async_mock_service(hass, "light", "turn_on")
    turn_off = async_mock_service(hass, "light", "turn_off")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Hallway",
        data={CONF_NAME: "Hallway"},
        options={
            CONF_LIGHT: LIGHT,
            CONF_OCCUPANCY: [MOTION],
            CONF_NIGHT_ENTITY: "input_boolean.quiet_hours",
            CONF_QUIET: "input_boolean.quiet_hours",
            "auto_brightness": 70.0,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    mode = _mode_entity(hass, entry)

    # Sun is down, quiet hours off → auto level, not the night light
    hass.states.async_set(MOTION, "on", {"device_class": "occupancy"})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "auto"
    assert turn_on[-1].data["brightness"] == 178

    # Late reports right after our own switching are no adjustment
    hass.states.async_set(LIGHT, "on", {"brightness": 100})
    await hass.async_block_till_done()
    hass.states.async_set(LIGHT, "on", {"brightness": 178})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "auto"

    # Dimmed up on the wall switch → manual, and it stays on after leaving
    freezer.tick(timedelta(seconds=10))
    hass.states.async_set(LIGHT, "on", {"brightness": 230})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "manual"
    hass.states.async_set(MOTION, "off", {"device_class": "occupancy"})
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "manual"
    assert not turn_off

    # Quiet hours: motion switches nothing on
    hass.states.async_set(LIGHT, "off")
    await hass.async_block_till_done()
    hass.states.async_set("input_boolean.quiet_hours", "on")
    hass.states.async_set(MOTION, "on", {"device_class": "occupancy"})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "off"


async def test_office_late_report_and_block(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A lamp reporting its own limit stays night; button off blocks until empty."""
    group, desk, enclosure = "light.ambilight_office", "light.desk", "light.enclosure"
    hue = {"color_mode": "color_temp", "min_color_temp_kelvin": 2237, "max_color_temp_kelvin": 6535}
    hass.states.async_set(group, "off", {"entity_id": [desk, enclosure]})
    hass.states.async_set(desk, "off", {})
    hass.states.async_set(enclosure, "off", {})
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})
    hass.states.async_set("sun.sun", "below_horizon")
    async_mock_service(hass, "light", "turn_on")
    turn_off = async_mock_service(hass, "light", "turn_off")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Office",
        data={CONF_NAME: "Office"},
        options={CONF_LIGHT: group, CONF_OCCUPANCY: [MOTION], CONF_BUTTON_IEEE: IEEE},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    mode = _mode_entity(hass, entry)

    hass.states.async_set(MOTION, "on", {"device_class": "motion"})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "night"
    hass.states.async_set(enclosure, "on", {**hue, "brightness": 26, "color_temp_kelvin": 2000})
    hass.states.async_set(group, "on", {"entity_id": [desk, enclosure]})
    await hass.async_block_till_done()

    # A minute later the lamp reports what it really does: 2237 K. Not a dimming.
    freezer.tick(timedelta(seconds=55))
    hass.states.async_set(enclosure, "on", {**hue, "brightness": 26, "color_temp_kelvin": 2237})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "night"

    # Dimmed up on the switch → manual
    hass.states.async_set(enclosure, "on", {**hue, "brightness": 90, "color_temp_kelvin": 2237})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "manual"

    # Button in manual → off. (With the sensor on it would go to night light, so
    # this is the moment the motion sensor has just dropped, as PIRs do.)
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})
    await hass.async_block_till_done()
    hass.bus.async_fire("zha_event", {"device_ieee": IEEE, "command": "off_press"})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "off"
    assert turn_off
    assert hass.states.get(mode).attributes["blocked"] is True
    hass.states.async_set(group, "off", {"entity_id": [desk, enclosure]})
    await hass.async_block_till_done()

    # Still in the room a few seconds later: motion does not bring it back
    freezer.tick(timedelta(seconds=5))
    hass.states.async_set(MOTION, "on", {"device_class": "motion"})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "off"

    # Room empty for the block delay (2 min) → motion works again
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=2, seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(mode).attributes["blocked"] is False
    hass.states.async_set(MOTION, "on", {"device_class": "motion"})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "night"


async def test_waits_for_light_after_restart(hass: HomeAssistant) -> None:
    """A group that is still unavailable at start is judged once it is back."""
    _states(hass)
    hass.states.async_set(LIGHT, "unavailable", {})
    async_mock_service(hass, "light", "turn_on")
    entry = await _setup(hass)
    mode = _mode_entity(hass, entry)
    assert hass.states.get(mode).state == "off"

    # The group comes back on: its first real state decides, as at start
    hass.states.async_set(LIGHT, "on", {"brightness": 26})
    await hass.async_block_till_done()
    assert hass.states.get(mode).state == "manual"
    assert hass.states.get(mode).attributes["reason"] == "restart"
