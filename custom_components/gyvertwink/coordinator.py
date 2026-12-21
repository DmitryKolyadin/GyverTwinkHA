"""Координатор GyverTwink — единственный источник состояния устройства.

Устройство по протоколу отдаёт только «общие» настройки (питание, яркость,
автосмена, таймер, число LED). Текущий эффект и его параметры (скорость,
масштаб, избранное) устройство сообщает лишь в ответ на команду выбора
эффекта, поэтому они хранятся локально в координаторе и переживают
перезапуск Home Assistant через Store.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_HOST,
    DEFAULT_SPEED,
    DOMAIN,
    EFFECTS,
    SCALE_MAX,
    SCALE_MIN,
    SPEED_CENTER,
    SPEED_MAX,
    SPEED_MIN,
    UPDATE_INTERVAL,
)
from .gyver_twink import GyverTwink

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1


def _clamp_or_none(value: Any, low: int, high: int) -> int | None:
    """Ограничить целое значение диапазоном; всё остальное считать неизвестным."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return max(low, min(high, value))


@dataclass(frozen=True)
class GyverTwinkData:
    """Снимок состояния гирлянды."""

    leds: int
    power: bool
    brightness: int
    auto_change: bool
    random_change: bool
    change_period: int
    timer_active: bool
    timer_value: int
    # Локально отслеживаемое состояние текущего эффекта (None — неизвестно).
    effect_index: int | None = None
    effect_speed: int | None = None  # байт протокола 1..255, 128 — центр
    effect_scale: int | None = None
    effect_favorite: bool | None = None

    @property
    def effect(self) -> str | None:
        """Имя текущего эффекта, если оно известно."""
        if self.effect_index is None or not 0 <= self.effect_index < len(EFFECTS):
            return None
        return EFFECTS[self.effect_index]

    @property
    def direction_reverse(self) -> bool | None:
        """Обратное направление? None, если скорость неизвестна."""
        if self.effect_speed is None:
            return None
        return self.effect_speed > SPEED_CENTER

    @property
    def speed(self) -> int | None:
        """Скорость 1..127 без учёта направления (None, если неизвестна)."""
        if self.effect_speed is None:
            return None
        return max(SPEED_MIN, min(SPEED_MAX, abs(self.effect_speed - SPEED_CENTER)))


class GyverTwinkCoordinator(DataUpdateCoordinator[GyverTwinkData]):
    """Опрос устройства по UDP и локальное состояние текущего эффекта."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Инициализация координатора для записи конфигурации."""
        self.entry = entry
        self.host: str = entry.options[CONF_HOST]
        self.twink = GyverTwink(self.host)
        self._store: Store = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._settings: dict[str, Any] | None = None
        self._effect_index: int | None = None
        self._effect_speed: int | None = None
        self._effect_scale: int | None = None
        self._effect_favorite: bool | None = None
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {self.host}",
            update_interval=timedelta(seconds=UPDATE_INTERVAL),
        )

    # --- сохранение/восстановление локального состояния эффекта ---

    async def async_load_persisted(self) -> None:
        """Загрузить последний известный эффект из Store (до первого опроса)."""
        data = await self._store.async_load()
        if not isinstance(data, dict):
            return
        index = data.get("effect_index")
        self._effect_index = (
            index if isinstance(index, int) and 0 <= index < len(EFFECTS) else None
        )
        self._effect_speed = _clamp_or_none(data.get("effect_speed"), SPEED_MIN, 255)
        self._effect_scale = _clamp_or_none(data.get("effect_scale"), SCALE_MIN, SCALE_MAX)
        favorite = data.get("effect_favorite")
        self._effect_favorite = favorite if isinstance(favorite, bool) else None

    async def _async_save_persisted(self) -> None:
        """Сохранить локальное состояние эффекта."""
        if self._effect_index is None:
            return
        await self._store.async_save(
            {
                "effect_index": self._effect_index,
                "effect_speed": self._effect_speed,
                "effect_scale": self._effect_scale,
                "effect_favorite": self._effect_favorite,
            }
        )

    # --- сборка снимка состояния ---

    def _build_data(self, settings: dict[str, Any]) -> GyverTwinkData:
        """Собрать снимок из настроек устройства и локального состояния эффекта."""
        return GyverTwinkData(
            leds=settings["leds"],
            power=settings["power"],
            brightness=settings["brightness"],
            auto_change=settings["auto_change"],
            random_change=settings["random_change"],
            change_period=settings["change_period"],
            timer_active=settings["timer_active"],
            timer_value=settings["timer_value"],
            effect_index=self._effect_index,
            effect_speed=self._effect_speed,
            effect_scale=self._effect_scale,
            effect_favorite=self._effect_favorite,
        )

    async def _async_update_data(self) -> GyverTwinkData:
        """Периодический опрос устройства."""
        try:
            settings = await self.hass.async_add_executor_job(self.twink.get_settings)
        except Exception as err:
            raise UpdateFailed(f"{self.host}: {err}") from err
        self._settings = settings
        return self._build_data(settings)

    async def _async_send(self, func, *args) -> None:
        """Отправить команду устройству, превратив ошибки обмена в HomeAssistantError."""
        try:
            await self.hass.async_add_executor_job(func, *args)
        except Exception as err:
            raise HomeAssistantError(f"GyverTwink {self.host}: {err}") from err

    async def _async_refresh_from_device(self) -> None:
        """Перечитать настройки после команды (иначе изменение не подтвердить)."""
        try:
            settings = await self.hass.async_add_executor_job(self.twink.get_settings)
        except Exception as err:  # noqa: BLE001 - команда уже отправлена, состояние обновится опросом
            _LOGGER.warning("%s: settings refresh failed: %s", self.host, err)
            return
        self._settings = settings
        self.async_set_updated_data(self._build_data(settings))

    def _publish_local_effect(self) -> None:
        """Опубликовать изменение эффекта без опроса устройства."""
        if self._settings is None:
            return
        self.async_set_updated_data(self._build_data(self._settings))

    # --- действия ---

    async def async_set_power(self, on: bool) -> None:
        """Включить/выключить гирлянду."""
        await self._async_send(self.twink.set_power, on)
        await self._async_refresh_from_device()

    async def async_set_brightness(self, value: int) -> None:
        """Задать яркость."""
        await self._async_send(self.twink.set_brightness, value)
        await self._async_refresh_from_device()

    async def async_turn_on(
        self, *, brightness: int | None = None, effect_index: int | None = None
    ) -> None:
        """Включить одной пачкой команд (яркость, эффект) и одним чтением ответа."""
        if effect_index is not None and not 0 <= effect_index < len(EFFECTS):
            raise HomeAssistantError(
                f"GyverTwink {self.host}: unknown effect index {effect_index}"
            )

        def _apply() -> dict | None:
            if brightness is not None:
                self.twink.set_brightness(brightness)
            self.twink.set_power(True)
            if effect_index is not None:
                return self.twink.select_effect(effect_index)
            return None

        try:
            reply = await self.hass.async_add_executor_job(_apply)
        except Exception as err:
            raise HomeAssistantError(f"GyverTwink {self.host}: {err}") from err

        if effect_index is not None:
            self._apply_effect_reply(effect_index, reply)
            await self._async_save_persisted()
        await self._async_refresh_from_device()

    def _apply_effect_reply(self, index: int, reply: dict | None) -> None:
        """Запомнить выбранный эффект и его параметры из ответа устройства."""
        self._effect_index = index
        if reply is None:
            self._effect_speed = None
            self._effect_scale = None
            self._effect_favorite = None
            return
        self._effect_speed = _clamp_or_none(reply.get("speed"), SPEED_MIN, 255)
        self._effect_scale = _clamp_or_none(reply.get("scale"), SCALE_MIN, SCALE_MAX)
        favorite = reply.get("favorite")
        self._effect_favorite = favorite if isinstance(favorite, bool) else None

    async def async_select_effect(self, index: int) -> None:
        """Выбрать эффект по номеру из канонического списка EFFECTS."""
        if not 0 <= index < len(EFFECTS):
            raise HomeAssistantError(
                f"GyverTwink {self.host}: unknown effect index {index}"
            )
        try:
            reply = await self.hass.async_add_executor_job(self.twink.select_effect, index)
        except Exception as err:
            raise HomeAssistantError(f"GyverTwink {self.host}: {err}") from err
        self._apply_effect_reply(index, reply)
        await self._async_save_persisted()
        self._publish_local_effect()

    async def async_set_speed_wire(self, wire: int) -> None:
        """Записать байт скорости (направление закодировано в значении)."""
        if not 1 <= wire <= 255:
            raise HomeAssistantError(f"GyverTwink {self.host}: speed out of range: {wire}")
        await self._async_send(self.twink.set_speed, wire)
        self._effect_speed = wire
        await self._async_save_persisted()
        self._publish_local_effect()

    async def async_set_direction(self, reverse: bool) -> None:
        """Переключить направление, сохранив текущую скорость."""
        data = self.data
        speed = (
            data.speed
            if data is not None and data.speed is not None
            else DEFAULT_SPEED
        )
        wire = SPEED_CENTER + speed if reverse else SPEED_CENTER - speed
        await self.async_set_speed_wire(wire)

    async def async_set_scale(self, value: int) -> None:
        """Задать масштаб текущего эффекта."""
        value = max(SCALE_MIN, min(SCALE_MAX, int(value)))
        await self._async_send(self.twink.set_scale, value)
        self._effect_scale = value
        await self._async_save_persisted()
        self._publish_local_effect()

    async def async_set_favorite(self, on: bool) -> None:
        """Пометить текущий эффект избранным."""
        await self._async_send(self.twink.set_favorite, on)
        self._effect_favorite = bool(on)
        await self._async_save_persisted()
        self._publish_local_effect()

    async def async_next_effect(self) -> None:
        """Перейти к следующему эффекту.

        Если текущий эффект известен, выбираем следующий номер явно — так
        устройство вернёт параметры нового эффекта (скорость/масштаб/избранное),
        и состояние в Home Assistant останется точным. Если номер неизвестен
        (например, эффект сменили приложением), используем команду «следующий»
        самой гирлянды.
        """
        if self._effect_index is None:
            await self._async_send(self.twink.next_effect)
            self._publish_local_effect()
            return
        await self.async_select_effect((self._effect_index + 1) % len(EFFECTS))

    async def async_set_auto_change(self, on: bool) -> None:
        """Включить/выключить автосмену эффектов на устройстве."""
        await self._async_send(self.twink.set_auto_change, on)
        await self._async_refresh_from_device()

    async def async_set_random_change(self, on: bool) -> None:
        """Включить/выключить случайный порядок смены эффектов."""
        await self._async_send(self.twink.set_random_change, on)
        await self._async_refresh_from_device()

    async def async_set_change_period(self, value: int) -> None:
        """Задать период смены эффектов, мин."""
        await self._async_send(self.twink.set_change_period, value)
        await self._async_refresh_from_device()

    async def async_set_timer(self, on: bool) -> None:
        """Включить/выключить таймер выключения."""
        await self._async_send(self.twink.set_timer, on)
        await self._async_refresh_from_device()

    async def async_set_timer_value(self, value: int) -> None:
        """Задать время до выключения, мин."""
        await self._async_send(self.twink.set_timer_value, value)
        await self._async_refresh_from_device()

    async def async_set_leds(self, count: int) -> None:
        """Задать количество светодиодов."""
        await self._async_send(self.twink.set_leds, count)
        await self._async_refresh_from_device()
