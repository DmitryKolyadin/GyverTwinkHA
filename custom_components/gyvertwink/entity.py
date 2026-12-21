"""База сущностей GyverTwink: общее устройство, имя через перевод, unique_id."""
from __future__ import annotations

import json
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEFAULT_NAME, DOMAIN
from .coordinator import GyverTwinkCoordinator

_MANIFEST = json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8"))


def build_device_info(entry: ConfigEntry) -> DeviceInfo:
    """Общая информация об устройстве для всех сущностей интеграции."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.options.get(CONF_NAME) or DEFAULT_NAME,
        manufacturer="@AlexGyver",
        model="GyverTwink",
        sw_version=_MANIFEST.get("version"),
        configuration_url="https://alexgyver.ru/gyvertwink/",
    )


class GyverTwinkEntity(CoordinatorEntity[GyverTwinkCoordinator]):
    """Базовый класс сущности: связь с координатором и устройством.

    unique_id строится как ``<entry_id>`` для основной сущности (свет) или
    ``<entry_id>_<key>`` для остальных — так идентификаторы совместимы с
    прежними версиями интеграции и реестр сущностей не рвётся.
    """

    _attr_has_entity_name = True

    def __init__(self, coordinator: GyverTwinkCoordinator, entry: ConfigEntry, key: str) -> None:
        """Инициализация сущности."""
        super().__init__(coordinator)
        self.entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{key}" if key else entry.entry_id
        self._attr_device_info = build_device_info(entry)
