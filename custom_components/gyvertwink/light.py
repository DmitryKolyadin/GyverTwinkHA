"""Свет: включение/выключение, яркость, выбор эффекта."""
from __future__ import annotations

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import EFFECTS
from .coordinator import GyverTwinkCoordinator
from .entity import GyverTwinkEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Настройка платформы light."""
    coordinator: GyverTwinkCoordinator = entry.runtime_data
    async_add_entities([GyverTwinkLight(coordinator, entry)])


class GyverTwinkLight(GyverTwinkEntity, LightEntity):
    """Гирлянда как light: питание, яркость и список канонических эффектов."""

    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = list(EFFECTS)
    _attr_icon = "mdi:pine-tree"

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Основная сущность устройства: unique_id = entry_id, имя = имя устройства."""
        super().__init__(coordinator, entry, "")

    @property
    def is_on(self) -> bool | None:
        """Питание гирлянды."""
        data = self.coordinator.data
        return data.power if data is not None else None

    @property
    def brightness(self) -> int | None:
        """Яркость 0..255."""
        data = self.coordinator.data
        return data.brightness if data is not None else None

    @property
    def effect(self) -> str | None:
        """Текущий эффект (локально отслеживаемый)."""
        data = self.coordinator.data
        return data.effect if data is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        """Включить, при необходимости задать яркость и эффект."""
        effect = kwargs.get(ATTR_EFFECT)
        effect_index: int | None = None
        if effect is not None:
            try:
                effect_index = EFFECTS.index(effect)
            except ValueError as err:
                raise HomeAssistantError(f"Unknown effect: {effect}") from err
        await self.coordinator.async_turn_on(
            brightness=kwargs.get(ATTR_BRIGHTNESS),
            effect_index=effect_index,
        )

    async def async_turn_off(self, **kwargs) -> None:
        """Выключить гирлянду."""
        await self.coordinator.async_set_power(False)
