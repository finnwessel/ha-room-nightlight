"""Constants for Room Night Light."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "room_nightlight"

CONF_NAME: Final = "name"
CONF_LIGHT: Final = "light"
CONF_LIGHTS: Final = "lights"
CONF_OCCUPANCY: Final = "occupancy_sensors"
CONF_ILLUMINANCE: Final = "illuminance_sensor"
CONF_LUX_THRESHOLD: Final = "lux_threshold"
CONF_QUIET: Final = "quiet_entity"
CONF_NIGHT_ENTITY: Final = "night_entity"
CONF_BUTTON_IEEE: Final = "button_ieee"
CONF_BUTTON_COMMAND: Final = "button_command"
CONF_BUTTON_BRIGHTNESS: Final = "button_brightness"
CONF_NIGHT_BRIGHTNESS: Final = "night_brightness"
CONF_NIGHT_KELVIN: Final = "night_kelvin"
CONF_NIGHT_COLOR: Final = "night_color"
CONF_AUTO_BRIGHTNESS: Final = "auto_brightness"
CONF_AUTO_KELVIN: Final = "auto_kelvin"
CONF_NIGHT_OFF_DELAY: Final = "night_off_delay"
CONF_AUTO_OFF_DELAY: Final = "auto_off_delay"
CONF_TRANSITION: Final = "transition"
CONF_BLOCK_DELAY: Final = "block_delay"

DEFAULTS: Final = {
    CONF_LUX_THRESHOLD: 25.0,
    CONF_BUTTON_COMMAND: "off_press",
    CONF_NIGHT_BRIGHTNESS: 10.0,
    CONF_NIGHT_KELVIN: 2000,
    CONF_AUTO_BRIGHTNESS: 40.0,
    CONF_AUTO_KELVIN: 2700,
    CONF_NIGHT_OFF_DELAY: 1.0,
    CONF_AUTO_OFF_DELAY: 2.0,
    CONF_TRANSITION: 1.0,
    CONF_BLOCK_DELAY: 2.0,
}

STORAGE_VERSION: Final = 1
SAVE_DELAY_SECONDS: Final = 5
MEMORY_SETTLE_SECONDS: Final = 3  # manual mode must be this old before saving
MEMORY_DEBOUNCE_SECONDS: Final = 2  # wait for slider movements to end
ADJUST_SETTLE_SECONDS: Final = 5  # late reports after our own switching are no adjustment
ADJUST_MIN_BRIGHTNESS: Final = 3  # of 255: smaller differences are rounding, not dimming
ADJUST_MIN_KELVIN: Final = 100

EVENT_MODE_CHANGED: Final = f"{DOMAIN}_mode_changed"
