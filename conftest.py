"""Фикстуры для тестов интеграции GyverTwink."""
from __future__ import annotations

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Разрешить загрузку custom_components из репозитория в тестах Home Assistant."""
    yield


@pytest.fixture(autouse=True, scope="session")
def mock_bluetooth_adapters():
    """Перекрываем одноимённую фикстуру плагина: Bluetooth тестам не нужен.

    Версия habluetooth в окружении уже не содержит habluetooth.util.recover_adapter,
    которую патчит плагин, поэтому его версия фикстуры здесь падает.
    """
    yield


@pytest.fixture(autouse=True)
def allow_local_sockets(socket_enabled):
    """Плагин HA блокирует сокеты — разрешаем их: тесты общаются с фейковой гирляндой по UDP."""
    yield
