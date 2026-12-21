"""Переключатели: направление, автосмена, случайная смена, таймер, избранное."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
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
    """Настройка платформы switch."""
    coordinator: GyverTwinkCoordinator = entry.runtime_data
    async_add_entities(
        [
            GyverTwinkDirectionSwitch(coordinator, entry),
            GyverTwinkAutoChangeSwitch(coordinator, entry),
            GyverTwinkRandomChangeSwitch(coordinator, entry),
            GyverTwinkOffTimerSwitch(coordinator, entry),
            GyverTwinkFavoriteSwitch(coordinator, entry),
        ]
    )


class GyverTwinkDirectionSwitch(GyverTwinkEntity, SwitchEntity):
    """Направление движения эффекта: ON — обратное, OFF — прямое.

    На устройстве направление закодировано в байте скорости (128 ± скорость),
    поэтому значение выводится из него же.
    """

    _key = "direction"
    _attr_translation_key = "direction"
    _attr_icon = "mdi:swap-horizontal"

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def is_on(self) -> bool | None:
        """Обратное направление? None, если скорость неизвестна."""
        data = self.coordinator.data
        return data.direction_reverse if data is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        """Включить обратное направление."""
        await self.coordinator.async_set_direction(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Включить прямое направление."""
        await self.coordinator.async_set_direction(False)


class GyverTwinkAutoChangeSwitch(GyverTwinkEntity, SwitchEntity):
    """Автоматическая смена эффектов на устройстве."""

    _key = "auto_change"
    _attr_translation_key = "auto_change"
    _attr_icon = "mdi:autorenew"

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def is_on(self) -> bool | None:
        """Состояние автосмены с устройства."""
        data = self.coordinator.data
        return data.auto_change if data is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        """Включить автосмену."""
        await self.coordinator.async_set_auto_change(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Выключить автосмену."""
        await self.coordinator.async_set_auto_change(False)


class GyverTwinkRandomChangeSwitch(GyverTwinkEntity, SwitchEntity):
    """Случайный порядок смены эффектов."""

    _key = "random_change"
    _attr_translation_key = "random_change"
    _attr_icon = "mdi:shuffle-variant"

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def is_on(self) -> bool | None:
        """Состояние режима случайной смены."""
        data = self.coordinator.data
        return data.random_change if data is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        """Включить случайную смену."""
        await self.coordinator.async_set_random_change(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Выключить случайную смену."""
        await self.coordinator.async_set_random_change(False)


class GyverTwinkOffTimerSwitch(GyverTwinkEntity, SwitchEntity):
    """Таймер автоматического выключения."""

    _key = "off_timer"
    _attr_translation_key = "off_timer"
    _attr_icon = "mdi:timer-off"

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def is_on(self) -> bool | None:
        """Таймер активен?"""
        data = self.coordinator.data
        return data.timer_active if data is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        """Включить таймер."""
        await self.coordinator.async_set_timer(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Выключить таймер."""
        await self.coordinator.async_set_timer(False)


class GyverTwinkFavoriteSwitch(GyverTwinkEntity, SwitchEntity):
    """Признак «в избранном» у текущего эффекта."""

    _key = "favorite"
    _attr_translation_key = "favorite"
    _attr_icon = "mdi:heart"

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def is_on(self) -> bool | None:
        """Текущий эффект в избранном?"""
        data = self.coordinator.data
        return data.effect_favorite if data is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        """Пометить текущий эффект избранным."""
        await self.coordinator.async_set_favorite(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Снять отметку избранного."""
        await self.coordinator.async_set_favorite(False)
