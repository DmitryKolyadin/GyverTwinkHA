"""Константы интеграции GyverTwink."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from homeassistant.const import CONF_HOST, CONF_NAME

DOMAIN = "gyvertwink"

__all__ = [
    "CHANGE_PERIOD_MAX",
    "CHANGE_PERIOD_MIN",
    "CONF_EFFECTS",
    "CONF_HOST",
    "CONF_NAME",
    "DEFAULT_NAME",
    "DEFAULT_SPEED",
    "DOMAIN",
    "EFFECTS",
    "LEDS_MAX",
    "LEDS_MIN",
    "SCALE_MAX",
    "SCALE_MIN",
    "SPEED_CENTER",
    "SPEED_MAX",
    "SPEED_MIN",
    "TIMER_MAX",
    "TIMER_MIN",
    "UPDATE_INTERVAL",
    "normalize_effects",
]

DEFAULT_NAME = "Гирлянда"

# Ключ опций записи с выбранным пользователем набором эффектов.
CONF_EFFECTS = "effects"

# Интервал опроса устройства, сек.
UPDATE_INTERVAL = 15

# Канонический список эффектов прошивки: индекс = номер эффекта в UDP-протоколе.
# Написания совпадают с оригинальным приложением (даже «Raibow») — не менять порядок и имена:
# номер эффекта отправляется на устройство как EFFECTS.index(имя).
EFFECTS: tuple[str, ...] = (
    "Party grad",
    "Raibow grad",
    "Stripe grad",
    "Sunset grad",
    "Pepsi grad",
    "Warm grad",
    "Cold grad",
    "Hot grad",
    "Pink grad",
    "Cyber grad",
    "RedWhite grad",
    "Party noise",
    "Raibow noise",
    "Stripe noise",
    "Sunset noise",
    "Pepsi noise",
    "Warm noise",
    "Cold noise",
    "Hot noise",
    "Pink noise",
    "Cyber noise",
    "RedWhite noise",
)

# Протокол скорости: один байт, 128 — центр; <128 — прямое направление, >128 — обратное.
SPEED_CENTER = 128
SPEED_MIN = 1
SPEED_MAX = 127
DEFAULT_SPEED = 64

SCALE_MIN = 1
SCALE_MAX = 255

CHANGE_PERIOD_MIN = 1
CHANGE_PERIOD_MAX = 10

LEDS_MIN = 1
LEDS_MAX = 1000

TIMER_MIN = 1
TIMER_MAX = 240


def normalize_effects(value: Any) -> list[str]:
    """Привести набор эффектов к списку известных имён в каноническом порядке.

    Принимает список (из формы/опций) или строку через запятую (старый формат).
    Неизвестные имена отбрасываются, пустой результат заменяется полным списком.
    """
    if isinstance(value, str):
        items: Iterable[Any] = value.split(",")
    elif isinstance(value, Iterable):
        items = value
    else:
        items = ()
    chosen = {str(item).strip() for item in items if str(item).strip()}
    result = [name for name in EFFECTS if name in chosen]
    return result or list(EFFECTS)
