"""Интеграционные тесты интеграции GyverTwink в настоящем ядре Home Assistant.

Устройство эмулируется UDP-сервером на 127.0.0.1:8888 (tests/fake_device.py).
"""
from __future__ import annotations

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gyvertwink import async_migrate_entry
from custom_components.gyvertwink.const import (
    CONF_EFFECTS,
    CONF_HOST,
    CONF_NAME,
    DEFAULT_NAME,
    DOMAIN,
    EFFECTS,
)
from custom_components.gyvertwink.diagnostics import async_get_config_entry_diagnostics
from fake_device import FakeGyverTwinkDevice

HOST = "127.0.0.1"

ENTITY_KEYS = (
    "",  # light
    "effect",
    "speed",
    "scale",
    "change_period",
    "led_amount",
    "timer_value",
    "direction",
    "auto_change",
    "random_change",
    "off_timer",
    "favorite",
    "next_effect",
)


@pytest.fixture
def device():
    """Фейковая гирлянда на 127.0.0.1:8888."""
    dev = FakeGyverTwinkDevice().start()
    yield dev
    dev.stop()


def _make_entry(**options_overrides) -> MockConfigEntry:
    """Запись конфигурации v2 с адресом локального фейкового устройства."""
    options = {
        CONF_HOST: HOST,
        CONF_NAME: DEFAULT_NAME,
        CONF_EFFECTS: list(EFFECTS),
    }
    options.update(options_overrides)
    return MockConfigEntry(
        domain=DOMAIN,
        title=options[CONF_NAME],
        data={},
        options=options,
        unique_id=options[CONF_HOST],
        version=2,
    )


async def _setup(hass, entry: MockConfigEntry) -> MockConfigEntry:
    """Загрузить запись и ускорить обмен (в тестах незачем ждать 0.5 с)."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entry.runtime_data.twink.min_gap = 0.05
    return entry


@pytest.fixture
async def entry(hass, device):
    """Настроенная запись с фейковым устройством."""
    entry = await _setup(hass, _make_entry())
    yield entry
    if entry.state.value == "loaded":
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


def _entity_id(hass, entry_id: str, key: str) -> str:
    """Найти entity_id по ключу unique_id ('' — свет)."""
    registry = er.async_get(hass)
    wanted = entry_id if not key else f"{entry_id}_{key}"
    for entity in er.async_entries_for_config_entry(registry, entry_id):
        if entity.unique_id == wanted:
            return entity.entity_id
    raise AssertionError(f"нет сущности с unique_id {wanted}")


def _ids(hass, entry) -> dict[str, str]:
    """Все entity_id интеграции по ключам."""
    return {key: _entity_id(hass, entry.entry_id, key) for key in ENTITY_KEYS}


async def _service(hass, domain: str, service: str, data: dict) -> None:
    """Вызвать сервис и дождаться обработки."""
    await hass.services.async_call(domain, service, data, blocking=True)
    await hass.async_block_till_done()


# --- настройка и сущности ---


async def test_setup_creates_entities_with_correct_states(hass, entry):
    """После загрузки все 13 сущностей на месте и показывают реальные данные устройства."""
    ids = _ids(hass, entry)
    assert len(ids) == len(ENTITY_KEYS)

    light = hass.states.get(ids[""])
    assert light.state == "on"
    assert light.attributes["brightness"] == 148
    assert light.attributes["effect"] is None
    assert light.attributes["supported_color_modes"] == ["brightness"]
    assert light.attributes["effect_list"] == list(EFFECTS)

    assert hass.states.get(ids["auto_change"]).state == "on"
    assert hass.states.get(ids["random_change"]).state == "off"
    assert hass.states.get(ids["off_timer"]).state == "off"
    assert hass.states.get(ids["led_amount"]).state == "200"
    assert hass.states.get(ids["change_period"]).state == "10"
    assert hass.states.get(ids["timer_value"]).state == "136"

    # Состояние эффекта до первого выбора неизвестно — не врём дефолтами.
    assert hass.states.get(ids["effect"]).state == "unknown"
    assert hass.states.get(ids["speed"]).state == "unknown"
    assert hass.states.get(ids["scale"]).state == "unknown"
    assert hass.states.get(ids["direction"]).state == "unknown"

    # Одно устройство и категории CONFIG у сервисных настроек.
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert len(devices) == 1
    assert devices[0].name == DEFAULT_NAME
    assert devices[0].model == "GyverTwink"
    assert devices[0].sw_version

    registry = er.async_get(hass)
    assert registry.async_get(ids["change_period"]).entity_category == "config"
    assert registry.async_get(ids["led_amount"]).entity_category == "config"
    assert registry.async_get(ids["speed"]).entity_category is None


async def test_config_flow_creates_entry_and_blocks_duplicate(hass, device):
    """Мастер настройки создаёт запись с нормализованным списком эффектов."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == "form"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_HOST: HOST,
            CONF_NAME: "Ёлка",
            CONF_EFFECTS: ["Warm noise", "Party grad"],
        },
    )
    assert result["type"] == "create_entry"
    entry = result["result"]
    assert entry.title == "Ёлка"
    assert entry.unique_id == HOST
    assert entry.options[CONF_EFFECTS] == ["Party grad", "Warm noise"]

    # Повторная попытка с тем же IP — отказ.
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_NAME: "Дубль"}
    )
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"


async def test_migration_from_v1(hass, device):
    """Запись старого формата (v1) мигрирует в options с нормализованным списком."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="192.168.0.8",
        data={CONF_HOST: HOST, CONF_EFFECTS: ["Warm noise", "Party grad"]},
        version=1,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.version == 2
    assert entry.data == {}
    assert entry.options == {
        CONF_HOST: HOST,
        CONF_NAME: DEFAULT_NAME,
        CONF_EFFECTS: ["Party grad", "Warm noise"],
    }
    assert entry.title == DEFAULT_NAME
    assert entry.unique_id == HOST

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entry.runtime_data.twink.min_gap = 0.05
    ids = _ids(hass, entry)
    assert hass.states.get(ids["effect"]).attributes["options"] == [
        "Party grad",
        "Warm noise",
    ]


# --- эффекты ---


async def test_select_effect_syncs_parameters_from_device(hass, entry, device):
    """Выбор эффекта берёт его реальные скорость/масштаб/избранное из ответа устройства."""
    ids = _ids(hass, entry)
    await _service(
        hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Stripe grad"}
    )

    index = EFFECTS.index("Stripe grad")
    params = device.effects[index]
    assert device.current_effect == index

    assert hass.states.get(ids["effect"]).state == "Stripe grad"
    assert hass.states.get(ids[""]).attributes["effect"] == "Stripe grad"
    assert hass.states.get(ids["speed"]).state == str(abs(params["speed"] - 128))
    assert hass.states.get(ids["scale"]).state == str(params["scale"])
    assert hass.states.get(ids["favorite"]).state == ("on" if params["favorite"] else "off")
    assert hass.states.get(ids["direction"]).state == (
        "on" if params["speed"] > 128 else "off"
    )


async def test_light_turn_on_with_brightness_and_effect(hass, entry, device):
    """light.turn_on с яркостью и эффектом шлёт всё одной пачкой и обновляет состояние."""
    ids = _ids(hass, entry)
    await _service(
        hass,
        "light",
        "turn_on",
        {"entity_id": ids[""], "brightness": 200, "effect": "Warm noise"},
    )

    index = EFFECTS.index("Warm noise")
    assert device.power is True
    assert device.brightness == 200
    assert device.current_effect == index

    state = hass.states.get(ids[""])
    assert state.state == "on"
    assert state.attributes["brightness"] == 200
    assert state.attributes["effect"] == "Warm noise"
    assert hass.states.get(ids["effect"]).state == "Warm noise"


async def test_light_turn_off(hass, entry, device):
    """light.turn_off выключает устройство."""
    ids = _ids(hass, entry)
    await _service(hass, "light", "turn_off", {"entity_id": ids[""]})
    assert device.power is False
    assert hass.states.get(ids[""]).state == "off"


async def test_turn_on_unknown_effect_raises(hass, entry):
    """Неизвестное имя эффекта — ошибка сервиса, устройство не трогаем."""
    ids = _ids(hass, entry)
    with pytest.raises(Exception):
        await _service(
            hass, "light", "turn_on", {"entity_id": ids[""], "effect": "No such effect"}
        )


async def test_next_effect_button_keeps_state_exact(hass, entry, device):
    """Кнопка «следующий эффект» выбирает следующий номер и подтягивает его параметры."""
    ids = _ids(hass, entry)
    await _service(
        hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Party grad"}
    )
    await _service(hass, "button", "press", {"entity_id": ids["next_effect"]})

    assert device.current_effect == 1
    assert hass.states.get(ids["effect"]).state == EFFECTS[1]
    assert hass.states.get(ids["speed"]).state == str(
        abs(device.effects[1]["speed"] - 128)
    )


async def test_next_effect_unknown_uses_device_command(hass, device):
    """Если эффект неизвестен, кнопка шлёт родную команду 2.6 и не выдумывает номер."""
    entry = await _setup(hass, _make_entry())
    ids = _ids(hass, entry)
    await _service(hass, "button", "press", {"entity_id": ids["next_effect"]})

    assert device.current_effect == 0  # было 21 → устройство само перешло к 0
    assert hass.states.get(ids["effect"]).state == "unknown"
    await hass.config_entries.async_unload(entry.entry_id)


# --- параметры эффекта ---


async def test_speed_and_direction_share_one_wire_value(hass, entry, device):
    """Скорость и направление — проекции одного байта 128 ± скорость."""
    ids = _ids(hass, entry)
    await _service(
        hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Party grad"}
    )
    # Эффект 0: прямое направление, скорость 30.
    assert hass.states.get(ids["speed"]).state == "30"
    assert hass.states.get(ids["direction"]).state == "off"

    await _service(
        hass, "number", "set_value", {"entity_id": ids["speed"], "value": 50}
    )
    assert device.effects[0]["speed"] == 128 - 50
    assert hass.states.get(ids["speed"]).state == "50"
    assert hass.states.get(ids["direction"]).state == "off"

    await _service(hass, "switch", "turn_on", {"entity_id": ids["direction"]})
    assert device.effects[0]["speed"] == 128 + 50
    assert hass.states.get(ids["direction"]).state == "on"
    assert hass.states.get(ids["speed"]).state == "50"

    await _service(
        hass, "number", "set_value", {"entity_id": ids["speed"], "value": 20}
    )
    assert device.effects[0]["speed"] == 128 + 20
    assert hass.states.get(ids["speed"]).state == "20"


async def test_scale_and_favorite_toggle(hass, entry, device):
    """Масштаб и «избранное» пишутся в текущий эффект и отражаются в состоянии."""
    ids = _ids(hass, entry)
    await _service(
        hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Party grad"}
    )
    await _service(
        hass, "number", "set_value", {"entity_id": ids["scale"], "value": 77}
    )
    assert device.effects[0]["scale"] == 77
    assert hass.states.get(ids["scale"]).state == "77"

    assert device.effects[0]["favorite"] is True
    await _service(hass, "switch", "turn_off", {"entity_id": ids["favorite"]})
    assert device.effects[0]["favorite"] is False
    assert hass.states.get(ids["favorite"]).state == "off"


async def test_device_level_settings_services(hass, entry, device):
    """Период смены, LED, автосмена, случайно, таймер и его время работают end-to-end."""
    ids = _ids(hass, entry)
    await _service(
        hass, "number", "set_value", {"entity_id": ids["change_period"], "value": 3}
    )
    assert device.change_period == 3
    assert hass.states.get(ids["change_period"]).state == "3"

    await _service(
        hass, "number", "set_value", {"entity_id": ids["led_amount"], "value": 300}
    )
    assert device.leds == 300
    assert hass.states.get(ids["led_amount"]).state == "300"

    await _service(hass, "switch", "turn_off", {"entity_id": ids["auto_change"]})
    assert device.auto_change is False
    assert hass.states.get(ids["auto_change"]).state == "off"

    await _service(hass, "switch", "turn_on", {"entity_id": ids["random_change"]})
    assert device.random_change is True

    await _service(hass, "switch", "turn_on", {"entity_id": ids["off_timer"]})
    assert device.timer_active is True
    await _service(
        hass, "number", "set_value", {"entity_id": ids["timer_value"], "value": 30}
    )
    assert device.timer_value == 30
    assert hass.states.get(ids["timer_value"]).state == "30"


# --- опции, перенастройка, персистентность ---


async def test_options_flow_updates_name_and_effect_subset(hass, entry):
    """Опции меняют имя и набор эффектов в select; свет по-прежнему умеет любой эффект."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_NAME: "Ёлка", CONF_EFFECTS: ["Party grad", "Warm noise"]},
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    assert entry.options[CONF_NAME] == "Ёлка"
    assert entry.options[CONF_EFFECTS] == ["Party grad", "Warm noise"]
    assert entry.options[CONF_HOST] == HOST
    entry.runtime_data.twink.min_gap = 0.05

    ids = _ids(hass, entry)
    assert hass.states.get(ids["effect"]).attributes["options"] == [
        "Party grad",
        "Warm noise",
    ]
    # Свет знает все 22 канонических эффекта и корректно маппит имя в номер.
    await _service(
        hass,
        "light",
        "turn_on",
        {"entity_id": ids[""], "effect": "Party noise"},
    )
    assert entry.runtime_data.data.effect_index == EFFECTS.index("Party noise")


async def test_reconfigure_flow_updates_address_and_name(hass, entry):
    """Reconfigure меняет имя/адрес и перезагружает запись."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_NAME: "Ёлка 2"}
    )
    assert result["type"] == "abort"
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()

    assert entry.title == "Ёлка 2"
    assert entry.options[CONF_NAME] == "Ёлка 2"
    assert entry.state.value == "loaded"


async def test_effect_state_persists_across_reload(hass, device):
    """Выбранный эффект и его параметры переживают перезагрузку интеграции."""
    entry = await _setup(hass, _make_entry())
    ids = _ids(hass, entry)
    await _service(
        hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Cyber noise"}
    )
    params = device.effects[EFFECTS.index("Cyber noise")]

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entry.runtime_data.twink.min_gap = 0.05

    ids = _ids(hass, entry)
    assert hass.states.get(ids["effect"]).state == "Cyber noise"
    assert hass.states.get(ids[""]).attributes["effect"] == "Cyber noise"
    assert hass.states.get(ids["scale"]).state == str(params["scale"])
    assert hass.states.get(ids["speed"]).state == str(abs(params["speed"] - 128))
    await hass.config_entries.async_unload(entry.entry_id)


async def test_diagnostics_and_unload(hass, entry):
    """Диагностика отдаёт сериализуемый снимок, выгрузка проходит без ошибок."""
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["entry"]["options"][CONF_HOST] == HOST
    assert diagnostics["coordinator"]["last_update_success"] is True
    assert diagnostics["coordinator"]["data"]["leds"] == 200
    assert diagnostics["coordinator"]["data"]["power"] is True

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
