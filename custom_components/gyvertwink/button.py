"""Кнопка перехода к следующему эффекту."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import GyverTwinkCoordinator
from .entity import GyverTwinkEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Настройка платформы button."""
    coordinator: GyverTwinkCoordinator = entry.runtime_data
    async_add_entities([GyverTwinkNextEffectButton(coordinator, entry)])


class GyverTwinkNextEffectButton(GyverTwinkEntity, ButtonEntity):
    """Следующий эффект по кругу (с сохранением точного состояния)."""

    _key = "next_effect"
    _attr_translation_key = "next_effect"
    _attr_icon = "mdi:skip-next"

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    async def async_press(self) -> None:
        """Переключить на следующий эффект."""
        await self.coordinator.async_next_effect()
