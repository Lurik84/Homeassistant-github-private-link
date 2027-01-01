"""GitHub Private Link."""
from .vault import seal


async def save_token(hass, entry, token):
    encrypted = await hass.async_add_executor_job(seal, hass.config.config_dir, token)
    data = dict(entry.data)
    data.pop("token", None)
    data["encrypted_token"] = encrypted
    hass.config_entries.async_update_entry(entry, data=data)


async def async_setup_entry(hass, entry):
    if "token" in entry.data:
        from homeassistant.exceptions import ConfigEntryNotReady
        try:
            await save_token(hass, entry, entry.data["token"])
        except (OSError, ValueError):
            raise ConfigEntryNotReady("Cannot secure GitHub credential") from None
    return True


async def async_unload_entry(hass, entry):
    return True
