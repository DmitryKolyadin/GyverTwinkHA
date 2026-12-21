"""Эффект как отдельная сущность select: заменяет input_select и автоматизации."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_EFFECTS, EFFECTS, normalize_effects
from .coordinator import GyverTwinkCoordinator
from .entity import GyverTwinkEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Настройка платформы select."""
    coordinator: GyverTwinkCoordinator = entry.runtime_data
    async_add_entities([GyverTwinkEffectSelect(coordinator, entry)])


class GyverTwinkEffectSelect(GyverTwinkEntity, SelectEntity):
    """Выбор эффекта: показывает набор из опций интеграции в каноническом порядке."""

    _attr_translation_key = "effect"
    _attr_icon = "mdi:palette"

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация сущности выбора эффекта."""
        super().__init__(coordinator, entry, "effect")
        self._attr_options = normalize_effects(entry.options.get(CONF_EFFECTS))

    @property
    def current_option(self) -> str | None:
        """Текущий эффект, если его имя входит в показанный список."""
        data = self.coordinator.data
        if data is None or data.effect is None:
            return None
        return data.effect if data.effect in self._attr_options else None

    async def async_select_option(self, option: str) -> None:
        """Выбрать эффект по имени (номер берётся из канонического списка)."""
        try:
            index = EFFECTS.index(option)
        except ValueError as err:
            raise HomeAssistantError(f"Unknown effect: {option}") from err
        await self.coordinator.async_select_effect(index)
