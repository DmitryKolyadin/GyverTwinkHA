"""Тесты нормализации списка эффектов (const.normalize_effects)."""
from __future__ import annotations

from custom_components.gyvertwink.const import EFFECTS, normalize_effects


def test_normalize_keeps_canonical_order():
    """Порядок имён всегда канонический — от него зависит номер эффекта на устройстве."""
    assert normalize_effects(["Warm noise", "Party grad"]) == ["Party grad", "Warm noise"]


def test_normalize_accepts_legacy_comma_string():
    """Старый формат опций «через запятую» понимается."""
    assert normalize_effects("Warm noise, Party grad") == ["Party grad", "Warm noise"]


def test_normalize_drops_unknown_and_falls_back_to_full_list():
    """Неизвестные имена отбрасываются; пустой результат — полный список."""
    assert normalize_effects(["Party grad", "No such effect"]) == ["Party grad"]
    assert normalize_effects(["No such effect"]) == list(EFFECTS)
    assert normalize_effects(None) == list(EFFECTS)
    assert normalize_effects([]) == list(EFFECTS)
