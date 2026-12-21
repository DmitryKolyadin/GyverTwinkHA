"""Клиент UDP-протокола гирлянды GyverTwink.

Протокол: https://github.com/AlexGyver/GyverTwink/blob/main/docs/UDP_protocol.txt
Запрос: ``b"GT"`` + команда. Ответ начинается с ``b"GT"`` и повторяет номер команды.

Модуль намеренно не зависит от Home Assistant: чистый stdlib.
"""
from __future__ import annotations

import socket
import threading
import time

DEFAULT_PORT = 8888
DEFAULT_TIMEOUT = 2.0

# Устройство игнорирует запросы, приходящие слишком часто: выдерживаем паузу.
MIN_REQUEST_GAP = 0.5

# Ограничения протокола.
MAX_LEDS = 25599  # два байта: count // 100, count % 100


class GyverTwinkError(Exception):
    """Ошибка обмена с гирляндой."""


class GyverTwinkTimeout(GyverTwinkError):
    """Устройство не ответило на запрос."""


class GyverTwink:
    """Управление гирляндой GyverTwink по UDP."""

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        timeout: float = DEFAULT_TIMEOUT,
        min_gap: float = MIN_REQUEST_GAP,
    ) -> None:
        """Создать клиент для гирлянды по адресу host."""
        self.host = host
        self.port = port
        self.address = (host, port)
        self.timeout = timeout
        self.min_gap = min_gap
        self._lock = threading.Lock()
        self._last_request = 0.0

    def _request(
        self,
        payload: bytes,
        *,
        wait_answer: bool = False,
        retries: int = 1,
        bufsize: int = 32,
    ) -> bytes | None:
        """Отправить пакет; при wait_answer вернуть тело ответа без префикса ``GT``."""
        with self._lock:
            gap = self.min_gap - (time.monotonic() - self._last_request)
            if gap > 0:
                time.sleep(gap)

            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                sock.settimeout(self.timeout)
                for attempt in range(retries + 1):
                    try:
                        sock.sendto(payload, self.address)
                        self._last_request = time.monotonic()
                        if not wait_answer:
                            return None
                        data, _ = sock.recvfrom(bufsize)
                    except TimeoutError as err:
                        if attempt >= retries:
                            raise GyverTwinkTimeout(
                                f"{self.host}: no answer to {payload!r}"
                            ) from err
                        continue

                    if not data.startswith(b"GT"):
                        raise GyverTwinkError(
                            f"{self.host}: unexpected answer {data!r}"
                        )
                    return data[2:]
                return None  # pragma: no cover
            finally:
                sock.close()

    @staticmethod
    def _frame(*body: int) -> bytes:
        """Собрать кадр протокола: ``GT`` + тело."""
        return bytes((ord("G"), ord("T"), *body))

    # --- чтение ---

    def get_settings(self) -> dict:
        """Прочитать настройки устройства (команда 1)."""
        answer = self._request(self._frame(1), wait_answer=True)
        if answer is None or len(answer) < 10:
            raise GyverTwinkError(f"{self.host}: short settings answer {answer!r}")
        body = answer[1:10]
        return {
            "leds": body[0] * 100 + body[1],
            "power": bool(body[2]),
            "brightness": body[3],
            "auto_change": bool(body[4]),
            "random_change": bool(body[5]),
            "change_period": body[6],
            "timer_active": bool(body[7]),
            "timer_value": body[8],
        }

    @classmethod
    def discover(cls, net_ip: str, timeout: float = 2.0) -> list[GyverTwink]:
        """Найти гирлянды в сети (broadcast, команда 0)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.settimeout(timeout)
            sock.sendto(b"GT\x00", (net_ip, DEFAULT_PORT))
            found: dict[str, GyverTwink] = {}
            while True:
                try:
                    data, server = sock.recvfrom(32)
                except TimeoutError:
                    break
                if data.startswith(b"GT") and server[0] not in found:
                    found[server[0]] = cls(server[0])
            return list(found.values())
        finally:
            sock.close()

    # --- команды управления (устройство не отвечает) ---

    def set_leds(self, count: int) -> None:
        """Задать количество светодиодов (команда 2.0)."""
        count = max(1, min(MAX_LEDS, int(count)))
        self._request(self._frame(2, 0, count // 100, count % 100))

    def set_power(self, _on: bool) -> None:
        """Включить/выключить питание (команда 2.1)."""
        self._request(self._frame(2, 1, 1 if _on else 0))

    def set_brightness(self, value: int) -> None:
        """Задать яркость 0..255 (команда 2.2)."""
        value = max(0, min(255, int(value)))
        self._request(self._frame(2, 2, value))

    def set_auto_change(self, _on: bool) -> None:
        """Включить/выключить автосмену эффектов (команда 2.3)."""
        self._request(self._frame(2, 3, 1 if _on else 0))

    def set_random_change(self, _on: bool) -> None:
        """Включить/выключить случайный порядок смены эффектов (команда 2.4)."""
        self._request(self._frame(2, 4, 1 if _on else 0))

    def set_change_period(self, value: int) -> None:
        """Задать период смены эффектов 1..10 минут (команда 2.5)."""
        value = max(1, min(10, int(value)))
        self._request(self._frame(2, 5, value))

    def next_effect(self) -> None:
        """Переключить на следующий эффект (команда 2.6)."""
        self._request(self._frame(2, 6))

    def set_timer(self, _on: bool) -> None:
        """Включить/выключить таймер выключения (команда 2.7)."""
        self._request(self._frame(2, 7, 1 if _on else 0))

    def set_timer_value(self, value: int) -> None:
        """Задать время до выключения 1..240 минут (команда 2.8)."""
        value = max(1, min(240, int(value)))
        self._request(self._frame(2, 8, value))

    # --- эффекты ---

    def select_effect(self, number: int) -> dict:
        """Выбрать эффект по номеру (команда 4.0) и вернуть его параметры."""
        answer = self._request(self._frame(4, 0, int(number)), wait_answer=True)
        if answer is None or len(answer) < 4:
            raise GyverTwinkError(f"{self.host}: short effect answer {answer!r}")
        body = answer[1:4]
        return {
            "favorite": bool(body[0]),
            "scale": body[1],
            "speed": body[2],
        }

    def set_favorite(self, _on: bool) -> None:
        """Пометить текущий эффект избранным (команда 4.1)."""
        self._request(self._frame(4, 1, 1 if _on else 0))

    def set_scale(self, value: int) -> None:
        """Задать масштаб текущего эффекта 1..255 (команда 4.2)."""
        value = max(1, min(255, int(value)))
        self._request(self._frame(4, 2, value))

    def set_speed(self, value: int) -> None:
        """Задать скорость текущего эффекта одним байтом 1..255 (команда 4.3)."""
        value = max(1, min(255, int(value)))
        self._request(self._frame(4, 3, value))

    def __repr__(self) -> str:
        """Представление объекта."""
        return f"GyverTwink({self.host}:{self.port})"
