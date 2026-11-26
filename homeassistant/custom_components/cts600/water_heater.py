"""Water heater entity: the electric heater's hot-water setpoint.

The panel calls it SÄHKÖVAS (in the LÄM.VESI menu below the idle screen),
measured at the tank top (T11). The setpoint is only known once the
service has seen that screen -- after a change from here, the "Read hot
water setpoint" button, or someone visiting it at the panel -- so the
target is unknown until then; setting one still works.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.water_heater import WaterHeaterEntity, WaterHeaterEntityFeature
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.const import ATTR_TEMPERATURE, PRECISION_TENTHS, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Cts600ConfigEntry
from .entity import Cts600Entity

# Mirrors the service's panel_settings.HOT_WATER_RANGE: a loose guard, the
# panel stops at its own limits and the service reports where it stopped.
MIN_TEMP = 10
MAX_TEMP = 80


async def async_setup_entry(
    hass: HomeAssistant, entry: Cts600ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([Cts600WaterHeater(entry.runtime_data)])


class Cts600WaterHeater(Cts600Entity, WaterHeaterEntity):
    _attr_translation_key = "hot_water"
    _attr_supported_features = WaterHeaterEntityFeature.TARGET_TEMPERATURE
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_precision = PRECISION_TENTHS  # the live tank-top value has tenths; the setpoint is whole
    _attr_target_temperature_step = 1
    _attr_min_temp = MIN_TEMP
    _attr_max_temp = MAX_TEMP

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "hot_water")

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.bus_live

    @property
    def current_operation(self) -> str | None:
        """On while the unit is (the idle screen says so); no operation modes."""
        mode = self.panel.get("mode") if self.panel else None
        if mode in (None, "unknown"):
            return None
        return STATE_OFF if mode == "off" else STATE_ON

    @property
    def target_temperature(self) -> float | None:
        setpoint = self.reading("hot_water_setpoint")
        return setpoint.get("number") if setpoint else None

    @property
    def current_temperature(self) -> float | None:
        live = (self.status.get("sensors") or {}).get("tank_top") or {}
        if live.get("status") == "ok" and live.get("value") is not None:
            return live["value"]
        tank = self.reading("tank_top")
        return tank.get("number") if tank else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        panel = self.panel or {}
        setpoint = self.reading("hot_water_setpoint")
        edit = self.status.get("edit") or {}
        return {
            "water_heating": panel.get("water_heating"),
            "setpoint_read_at": self.coordinator.local_time(setpoint["at"]) if setpoint else None,
            "settings_change_running": bool(edit.get("running")),
            "settings_change_message": edit.get("message"),
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return
        await self._call(self.coordinator.client.settings, hot_water=round(temperature))
