"""Тесты UDP-клиента протокола GyverTwink на реальных сокетах."""
from __future__ import annotations

import time

import pytest

from custom_components.gyvertwink.gyver_twink import (
    GyverTwink,
    GyverTwinkError,
    GyverTwinkTimeout,
)
from fake_device import FakeGyverTwinkDevice

PORT = 18900


@pytest.fixture
def device():
    """Фейковая гирлянда на отдельном порту."""
    dev = FakeGyverTwinkDevice(port=PORT).start()
    yield dev
    dev.stop()


def _client(device: FakeGyverTwinkDevice, **kwargs) -> GyverTwink:
    """Клиент, направленный на фейковое устройство."""
    kwargs.setdefault("min_gap", 0.05)
    kwargs.setdefault("timeout", 0.5)
    return GyverTwink(device.address[0], port=device.address[1], **kwargs)


def _call(device: FakeGyverTwinkDevice, func, *args) -> None:
    """Выполнить команду без ответа и дождаться, пока устройство её обработает."""
    expected = len(device.requests) + 1
    func(*args)
    device.wait_requests(expected)


def test_get_settings_parses_all_fields(device):
    """Команда 1 разбирается в словарь настроек без потерь."""
    settings = _client(device).get_settings()
    assert settings == {
        "leds": 200,
        "power": True,
        "brightness": 148,
        "auto_change": True,
        "random_change": False,
        "change_period": 10,
        "timer_active": False,
        "timer_value": 136,
    }


def test_setters_change_device_state(device):
    """Команды 2.x доезжают до устройства и меняют его состояние."""
    twink = _client(device)
    _call(device, twink.set_leds, 234)
    assert device.leds == 234
    _call(device, twink.set_power, False)
    assert device.power is False
    _call(device, twink.set_brightness, 77)
    assert device.brightness == 77
    _call(device, twink.set_auto_change, False)
    assert device.auto_change is False
    _call(device, twink.set_random_change, True)
    assert device.random_change is True
    _call(device, twink.set_change_period, 3)
    assert device.change_period == 3
    _call(device, twink.set_timer, True)
    assert device.timer_active is True
    _call(device, twink.set_timer_value, 30)
    assert device.timer_value == 30
    _call(device, twink.next_effect)
    assert device.current_effect == 0  # был 21, по кругу


def test_select_effect_returns_parameters(device):
    """Команда 4.0 выбирает эффект и возвращает его параметры."""
    twink = _client(device)
    reply = twink.select_effect(2)
    assert device.current_effect == 2
    expected = device.effects[2]
    assert reply == {
        "favorite": expected["favorite"],
        "scale": expected["scale"],
        "speed": expected["speed"],
    }


def test_effect_commands_apply_to_current_effect(device):
    """Команды 4.1..4.3 меняют текущий эффект."""
    twink = _client(device)
    twink.select_effect(3)
    _call(device, twink.set_favorite, True)
    assert device.effects[3]["favorite"] is True
    _call(device, twink.set_scale, 99)
    assert device.effects[3]["scale"] == 99
    _call(device, twink.set_speed, 200)
    assert device.effects[3]["speed"] == 200


def test_values_are_clamped(device):
    """Клиент не отправляет на устройство значения вне допустимых диапазонов."""
    twink = _client(device)
    _call(device, twink.set_brightness, 999)
    assert device.brightness == 255
    _call(device, twink.set_change_period, 0)
    assert device.change_period == 1
    _call(device, twink.set_timer_value, 1000)
    assert device.timer_value == 240


def test_rate_limit_keeps_gap_between_requests(device):
    """Два запроса подряд приходят на устройство с паузой min_gap."""
    twink = _client(device, min_gap=0.25)
    _call(device, twink.set_power, True)
    _call(device, twink.set_brightness, 100)
    stamps = [stamp for stamp, _ in device.requests]
    assert len(stamps) == 2
    assert stamps[1] - stamps[0] >= 0.2


def test_silent_device_times_out(device):
    """Молчащее устройство даёт GyverTwinkTimeout, а не зависание."""
    device.silent = True
    twink = _client(device, timeout=0.2)
    started = time.monotonic()
    with pytest.raises(GyverTwinkTimeout):
        twink.get_settings()
    assert time.monotonic() - started < 2


def test_short_or_garbage_answer_raises(device):
    """Битый ответ — GyverTwinkError, а не IndexError."""
    twink = _client(device)
    device.raw_answer = b"XX\x01\x02"
    with pytest.raises(GyverTwinkError):
        twink.get_settings()
    device.raw_answer = b"GT\x01\x02"
    with pytest.raises(GyverTwinkError):
        twink.get_settings()
    device.raw_answer = b"GT\x04\x00"
    with pytest.raises(GyverTwinkError):
        twink.select_effect(0)
