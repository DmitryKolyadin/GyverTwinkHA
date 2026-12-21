"""Мастер настройки, изменение параметров и смена адреса устройства."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import CONF_EFFECTS, CONF_HOST, CONF_NAME, DEFAULT_NAME, DOMAIN, EFFECTS, normalize_effects


def _effects_selector() -> SelectSelector:
    """Селектор набора эффектов (множественный выбор из канонического списка)."""
    return SelectSelector(
        SelectSelectorConfig(
            options=list(EFFECTS),
            multiple=True,
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


class GyverTwinkConfigFlow(ConfigFlow, domain=DOMAIN):
    """Первичная настройка интеграции."""

    VERSION = 2

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        """Ввод IP-адреса, имени устройства и набора эффектов."""
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            await self.async_set_unique_id(host)
            self._abort_if_unique_id_configured()
            effects = normalize_effects(user_input.get(CONF_EFFECTS))
            name = (user_input.get(CONF_NAME) or DEFAULT_NAME).strip() or DEFAULT_NAME
            return self.async_create_entry(
                title=name,
                data={},
                options={
                    CONF_HOST: host,
                    CONF_NAME: name,
                    CONF_EFFECTS: effects,
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): cv.string,
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
                    vol.Optional(CONF_EFFECTS, default=list(EFFECTS)): _effects_selector(),
                }
            ),
        )

    async def async_step_reconfigure(
        self, user_input: dict | None = None
    ) -> ConfigFlowResult:
        """Смена адреса и имени устройства для существующей записи."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            name = (user_input.get(CONF_NAME) or DEFAULT_NAME).strip() or DEFAULT_NAME
            for other in self._async_current_entries():
                if other.entry_id != entry.entry_id and other.unique_id == host:
                    errors[CONF_HOST] = "already_configured"
                    break
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    options={
                        CONF_HOST: host,
                        CONF_NAME: name,
                        CONF_EFFECTS: list(entry.options.get(CONF_EFFECTS) or EFFECTS),
                    },
                    title=name,
                    unique_id=host,
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_HOST, default=entry.options.get(CONF_HOST, "")
                    ): cv.string,
                    vol.Optional(
                        CONF_NAME,
                        default=entry.options.get(CONF_NAME, DEFAULT_NAME),
                    ): cv.string,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Создать обработчик опций (запись берётся из свойства config_entry)."""
        return GyverTwinkOptionsFlow()


class GyverTwinkOptionsFlow(OptionsFlow):
    """Параметры записи: имя устройства и набор эффектов в интерфейсе."""

    async def async_step_init(self, user_input: dict | None = None) -> ConfigFlowResult:
        """Форма изменения имени и списка эффектов."""
        entry = self.config_entry

        if user_input is not None:
            name = (user_input.get(CONF_NAME) or DEFAULT_NAME).strip() or DEFAULT_NAME
            effects = normalize_effects(user_input.get(CONF_EFFECTS))
            return self.async_create_entry(
                title="",
                data={
                    CONF_HOST: entry.options[CONF_HOST],
                    CONF_NAME: name,
                    CONF_EFFECTS: effects,
                },
            )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_NAME,
                        default=entry.options.get(CONF_NAME, DEFAULT_NAME),
                    ): cv.string,
                    vol.Optional(
                        CONF_EFFECTS,
                        default=list(entry.options.get(CONF_EFFECTS) or EFFECTS),
                    ): _effects_selector(),
                }
            ),
        )
