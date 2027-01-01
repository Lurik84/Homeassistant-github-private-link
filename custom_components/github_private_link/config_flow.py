"""Configure credentials and explicitly select a release."""
import re

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .installer import LIMIT, install

DOMAIN = "github_private_link"


async def fetch(hass, data, tag=None):
    repo = data["repo"]
    if not re.fullmatch(r"[\w-]+/[\w.-]+", repo, re.ASCII) or repo.split("/")[1] in (".", ".."):
        raise ValueError
    endpoint = "releases?per_page=100"
    if tag is not None:
        if not re.fullmatch(r"[\w.+-][\w.+/-]*", tag) or any(
            p in ("", ".", "..") for p in tag.split("/")
        ):
            raise ValueError
        endpoint = f"zipball/refs/tags/{tag}"
    headers = {"Authorization": "Bearer " + data["token"]}
    async with async_get_clientsession(hass).get(
        f"https://api.github.com/repos/{repo}/{endpoint}", headers=headers,
        allow_redirects=False, timeout=30
    ) as response:
        if tag is None:
            response.raise_for_status()
            return [r for r in await response.json() if not r["draft"]]
        url = response.headers.get("Location", "")
        if response.status != 302 or not url.startswith("https://codeload.github.com/"):
            raise ValueError
    # Signed URL, never forward the GitHub token.
    async with async_get_clientsession(hass).get(url, allow_redirects=False, timeout=120) as response:
        if response.status != 200:
            raise ValueError
        buf = bytearray()
        async for chunk in response.content.iter_chunked(65536):
            buf.extend(chunk)
            if len(buf) > LIMIT:
                raise ValueError
        return buf


class PrivateLinkFlow(config_entries.ConfigFlow, domain=DOMAIN):
    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Releases()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input:
            repo = user_input["repo"].strip().removeprefix("https://github.com/").rstrip("/")
            user_input["repo"] = repo.removesuffix("/releases").removesuffix(".git")
            domain = user_input["domain"]
            if not re.fullmatch("[a-z][a-z0-9_]*", domain) or domain in ("hacs", DOMAIN):
                errors["domain"] = "invalid_domain"
            else:
                await self.async_set_unique_id(domain)
                self._abort_if_unique_id_configured()
                try:
                    await fetch(self.hass, user_input)
                except Exception:
                    errors["base"] = "connection"
                else:
                    return self.async_create_entry(title=domain, data=user_input)
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required("repo"): str,
            vol.Required("domain"): str,
            vol.Required("token"): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
        }))


class Releases(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        data = self.config_entry.data
        if user_input:
            tag = user_input["tag"]
            if not user_input["confirm"] or tag not in self.tags:
                return self.async_abort(reason="cancelled")
            try:
                content = await fetch(self.hass, data, tag)
                await self.hass.async_add_executor_job(
                    install, self.hass.config.config_dir, data["domain"], content
                )
            except Exception:
                return self.async_abort(reason="failed")
            return self.async_create_entry(title="", data={"tag": tag})
        try:
            releases = await fetch(self.hass, data)
        except Exception:
            return self.async_abort(reason="connection")
        self.tags = {r["tag_name"]: r["tag_name"] + (" (Pre-release)" if r["prerelease"] else "")
                     for r in releases}
        if not self.tags:
            return self.async_abort(reason="empty")
        return self.async_show_form(step_id="init", description_placeholders={
            "repo": data["repo"], "domain": data["domain"],
            "last": self.config_entry.options.get("tag", "—")
        }, data_schema=vol.Schema({
            vol.Required("tag"): vol.In(self.tags),
            vol.Required("confirm", default=False): bool,
        }))
