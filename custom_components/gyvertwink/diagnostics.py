"""Диагностика интеграции: кнопка «Скачать диагностику» на странице устройства."""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .coordinator import GyverTwinkCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Снимок настроек записи и состояния координатора."""
    coordinator: GyverTwinkCoordinator = entry.runtime_data
    return {
        "entry": {
            "version": entry.version,
            "title": entry.title,
            "unique_id": entry.unique_id,
            "options": dict(entry.options),
        },
        "coordinator": {
            "host": coordinator.host,
            "last_update_success": coordinator.last_update_success,
            "update_interval": str(coordinator.update_interval),
            "data": asdict(coordinator.data) if coordinator.data is not None else None,
        },
    }
