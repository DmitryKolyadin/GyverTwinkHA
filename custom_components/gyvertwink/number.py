"""Числовые параметры: скорость, масштаб, период смены, LED, таймер."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CHANGE_PERIOD_MAX,
    CHANGE_PERIOD_MIN,
    LEDS_MAX,
    LEDS_MIN,
    SCALE_MAX,
    SCALE_MIN,
    SPEED_CENTER,
    SPEED_MAX,
    SPEED_MIN,
    TIMER_MAX,
    TIMER_MIN,
)
from .coordinator import GyverTwinkCoordinator
from .entity import GyverTwinkEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Настройка платформы number."""
    coordinator: GyverTwinkCoordinator = entry.runtime_data
    async_add_entities(
        [
            GyverTwinkSpeedNumber(coordinator, entry),
            GyverTwinkScaleNumber(coordinator, entry),
            GyverTwinkChangePeriodNumber(coordinator, entry),
            GyverTwinkLedAmountNumber(coordinator, entry),
            GyverTwinkTimerValueNumber(coordinator, entry),
        ]
    )


class GyverTwinkSpeedNumber(GyverTwinkEntity, NumberEntity):
    """Скорость эффекта 1..127 (направление — отдельный переключатель)."""

    _key = "speed"
    _attr_translation_key = "speed"
    _attr_icon = "mdi:speedometer"
    _attr_native_min_value = SPEED_MIN
    _attr_native_max_value = SPEED_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def native_value(self) -> float | None:
        """Текущая скорость или None, если она неизвестна."""
        data = self.coordinator.data
        return data.speed if data is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Задать скорость, сохранив направление."""
        speed = max(SPEED_MIN, min(SPEED_MAX, int(round(value))))
        data = self.coordinator.data
        reverse = bool(data is not None and data.direction_reverse)
        wire = SPEED_CENTER + speed if reverse else SPEED_CENTER - speed
        await self.coordinator.async_set_speed_wire(wire)


class GyverTwinkScaleNumber(GyverTwinkEntity, NumberEntity):
    """Масштаб (размер пятна) текущего эффекта 1..255."""

    _key = "scale"
    _attr_translation_key = "scale"
    _attr_icon = "mdi:resize"
    _attr_native_min_value = SCALE_MIN
    _attr_native_max_value = SCALE_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def native_value(self) -> float | None:
        """Масштаб текущего эффекта."""
        data = self.coordinator.data
        return data.effect_scale if data is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Задать масштаб."""
        await self.coordinator.async_set_scale(int(round(value)))


class GyverTwinkChangePeriodNumber(GyverTwinkEntity, NumberEntity):
    """Период автоматической смены эффектов, минут."""

    _key = "change_period"
    _attr_translation_key = "change_period"
    _attr_icon = "mdi:timer-outline"
    _attr_native_min_value = CHANGE_PERIOD_MIN
    _attr_native_max_value = CHANGE_PERIOD_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def native_value(self) -> float | None:
        """Период смены с устройства."""
        data = self.coordinator.data
        return data.change_period if data is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Задать период смены."""
        await self.coordinator.async_set_change_period(int(round(value)))


class GyverTwinkLedAmountNumber(GyverTwinkEntity, NumberEntity):
    """Количество светодиодов в гирлянде (настройка устройства)."""

    _key = "led_amount"
    _attr_translation_key = "led_amount"
    _attr_icon = "mdi:led-strip-variant"
    _attr_native_min_value = LEDS_MIN
    _attr_native_max_value = LEDS_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def native_value(self) -> float | None:
        """Количество LED с устройства."""
        data = self.coordinator.data
        return data.leds if data is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Задать количество LED."""
        await self.coordinator.async_set_leds(int(round(value)))


class GyverTwinkTimerValueNumber(GyverTwinkEntity, NumberEntity):
    """Через сколько минут выключить гирлянду (при включённом таймере)."""

    _key = "timer_value"
    _attr_translation_key = "timer_value"
    _attr_icon = "mdi:timer-off-outline"
    _attr_native_min_value = TIMER_MIN
    _attr_native_max_value = TIMER_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, self._key)

    @property
    def native_value(self) -> float | None:
        """Время таймера с устройства."""
        data = self.coordinator.data
        return data.timer_value if data is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Задать время таймера."""
        await self.coordinator.async_set_timer_value(int(round(value)))
