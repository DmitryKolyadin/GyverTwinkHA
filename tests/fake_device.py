"""Эмулятор гирлянды GyverTwink по UDP для тестов."""
from __future__ import annotations

import socket
import threading
import time

EFFECT_COUNT = 22


class FakeGyverTwinkDevice:
    """UDP-сервер на localhost, повторяющий протокол устройства.

    По умолчанию слушает 127.0.0.1:8888 — тот же порт, что и настоящая гирлянда.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 8888) -> None:
        """Создать и привязать сокет (но ещё не запустить поток)."""
        self.address = (host, port)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(self.address)
        self._sock.settimeout(0.05)
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._serve, daemon=True)

        # Состояние устройства.
        self.leds = 200
        self.power = True
        self.brightness = 148
        self.auto_change = True
        self.random_change = False
        self.change_period = 10
        self.timer_active = False
        self.timer_value = 136
        self.current_effect = 21
        self.effects = {n: self._default_effect(n) for n in range(EFFECT_COUNT)}

        # Управление поведением для проверки ошибок.
        self.silent = False
        self.raw_answer: bytes | None = None

        # Журнал запросов: (монотонное время, байты).
        self.requests: list[tuple[float, list[int]]] = []

    @staticmethod
    def _default_effect(number: int) -> dict:
        """Параметры эффекта по умолчанию: у чётных прямое направление, у нечётных обратное."""
        if number % 2 == 0:
            speed = 128 - (30 + number)
        else:
            speed = 128 + (30 + number)
        return {"favorite": number % 3 == 0, "scale": 50 + number, "speed": speed}

    # --- жизненный цикл ---

    def start(self) -> FakeGyverTwinkDevice:
        """Запустить обработку пакетов в фоновом потоке."""
        self._thread.start()
        return self

    def stop(self) -> None:
        """Остановить поток и закрыть сокет."""
        self._stop.set()
        self._thread.join(timeout=2)
        self._sock.close()

    def __enter__(self) -> FakeGyverTwinkDevice:
        """Контекстный менеджер."""
        return self.start()

    def __exit__(self, *exc) -> None:
        """Контекстный менеджер."""
        self.stop()

    # --- обработка ---

    def _serve(self) -> None:
        """Приём и обработка датаграмм."""
        while not self._stop.is_set():
            try:
                data, peer = self._sock.recvfrom(64)
            except TimeoutError:
                continue
            except OSError:
                break
            received_at = time.monotonic()
            if self.silent:
                continue
            reply = self.raw_answer if self.raw_answer is not None else self._handle(data)
            if reply is not None:
                self._sock.sendto(reply, peer)
            with self._lock:
                self.requests.append((received_at, list(data)))

    def wait_requests(self, count: int, timeout: float = 2.0) -> None:
        """Дождаться, пока устройство обработает не меньше count запросов."""
        deadline = time.monotonic() + timeout
        while len(self.requests) < count and time.monotonic() < deadline:
            time.sleep(0.01)
        if len(self.requests) < count:
            raise AssertionError(f"устройство получило {len(self.requests)} запросов вместо {count}")

    def _handle(self, data: bytes) -> bytes | None:
        """Выполнить команду протокола и собрать ответ."""
        if len(data) < 3 or data[:2] != b"GT":
            return None
        command = data[2]
        if command == 1:
            return b"GT" + bytes(
                (
                    1,
                    self.leds // 100,
                    self.leds % 100,
                    int(self.power),
                    self.brightness,
                    int(self.auto_change),
                    int(self.random_change),
                    self.change_period,
                    int(self.timer_active),
                    self.timer_value,
                )
            )
        if command == 2:
            sub = data[3]
            if sub == 0 and len(data) >= 6:
                self.leds = data[4] * 100 + data[5]
            elif sub == 1:
                self.power = bool(data[4])
            elif sub == 2:
                self.brightness = data[4]
            elif sub == 3:
                self.auto_change = bool(data[4])
            elif sub == 4:
                self.random_change = bool(data[4])
            elif sub == 5:
                self.change_period = data[4]
            elif sub == 6:
                self.current_effect = (self.current_effect + 1) % EFFECT_COUNT
            elif sub == 7:
                self.timer_active = bool(data[4])
            elif sub == 8:
                self.timer_value = data[4]
            return None
        if command == 4:
            sub = data[3]
            effect = self.effects[self.current_effect]
            if sub == 0:
                self.current_effect = data[4] % EFFECT_COUNT
                effect = self.effects[self.current_effect]
                return b"GT" + bytes(
                    (
                        4,
                        int(effect["favorite"]),
                        effect["scale"],
                        effect["speed"],
                    )
                )
            if sub == 1:
                effect["favorite"] = bool(data[4])
            elif sub == 2:
                effect["scale"] = data[4]
            elif sub == 3:
                effect["speed"] = data[4]
            return None
        return None
