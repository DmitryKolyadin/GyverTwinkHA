"""Интеграция GyverTwink для Home Assistant: умная гирлянда по локальному UDP."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import (
    CONF_EFFECTS,
    CONF_HOST,
    CONF_NAME,
    DEFAULT_NAME,
    EFFECTS,
    normalize_effects,
)
from .coordinator import GyverTwinkCoordinator

PLATFORMS: list[Platform] = [
    Platform.LIGHT,
    Platform.SELECT,
    Platform.NUMBER,
    Platform.SWITCH,
    Platform.BUTTON,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Настроить интеграцию из записи конфигурации."""
    coordinator = GyverTwinkCoordinator(hass, entry)
    await coordinator.async_load_persisted()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Выгрузить интеграцию."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Перезагрузить запись после изменения опций (имя, набор эффектов)."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Миграция записи старого формата (v1: host/effects в data) в v2 (всё в options)."""
    if entry.version > 2:
        # Запись создана более новой версией интеграции — работать с ней нельзя.
        return False

    if entry.version == 1:
        conf = {**entry.data, **entry.options}
        host = conf.get(CONF_HOST)
        if not host:
            return False
        effects = normalize_effects(conf.get(CONF_EFFECTS))
        name = (conf.get(CONF_NAME) or DEFAULT_NAME).strip() or DEFAULT_NAME
        hass.config_entries.async_update_entry(
            entry,
            data={},
            options={CONF_HOST: host, CONF_NAME: name, CONF_EFFECTS: effects},
            title=name,
            unique_id=host,
            version=2,
        )
    return True
