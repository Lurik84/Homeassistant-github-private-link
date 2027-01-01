"""Configure credentials and explicitly select a release."""
import re

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import persistent_notification
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import save_token
from .vault import seal, unseal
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
            if response.status in (401, 403, 404):
                raise PermissionError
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


async def github(hass, token, endpoint):
    async with async_get_clientsession(hass).get(
        "https://api.github.com/" + endpoint,
        headers={"Authorization": "Bearer " + token},
        timeout=30, allow_redirects=False,
    ) as response:
        if response.status != 200:
            raise ValueError
        return await response.json()


async def repositories(hass, token, base):
    base = base.strip().rstrip("/")
    if not re.fullmatch(r"https://github\.com(?:/[a-zA-Z0-9-]+)?", base):
        raise ValueError
    owner = base.removeprefix("https://github.com").strip("/").lower()
    names = []
    page = 1
    while True:
        rows = await github(hass, token, f"user/repos?visibility=private&per_page=100&page={page}")
        for row in rows:
            name = row["full_name"]
            if row["private"] and (not owner or name.split("/")[0].lower() == owner):
                names.append(name)
        if len(rows) < 100:
            return sorted(names, key=str.lower)
        page += 1


class PrivateLinkFlow(config_entries.ConfigFlow, domain=DOMAIN):
    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Releases()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input:
            self.token = user_input["token"].strip()
            try:
                self.repos = await repositories(self.hass, self.token, user_input["base"])
            except Exception:
                errors["base"] = "connection"
            else:
                if self.repos:
                    return await self.async_step_repository()
                errors["base"] = "no_repos"
            self.token = None
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required("base", default="https://github.com"): str,
            vol.Required("token"): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
        }))

    async def async_step_repository(self, user_input=None):
        errors = {}
        if user_input and user_input["repo"] in self.repos:
            self.repo = user_input["repo"]
            try:
                rows = await github(self.hass, self.token,
                                    f"repos/{self.repo}/contents/custom_components")
                self.domains = sorted(
                    r["name"] for r in rows if r["type"] == "dir"
                    and re.fullmatch("[a-z][a-z0-9_]*", r["name"])
                    and r["name"] not in ("hacs", DOMAIN)
                )
            except Exception:
                self.domains = []
            if self.domains:
                return await self.async_step_component()
            errors["base"] = "missing"
        return self.async_show_form(step_id="repository", errors=errors,
            data_schema=vol.Schema({vol.Required("repo"): vol.In(self.repos)}))

    async def async_step_component(self, user_input=None):
        if user_input is None:
            return self.async_show_form(step_id="component", data_schema=vol.Schema({
                vol.Required("domain", default=self.domains[0]): vol.In(self.domains)
            }))
        domain = user_input["domain"]
        await self.async_set_unique_id(domain)
        self._abort_if_unique_id_configured()
        try:
            encrypted = await self.hass.async_add_executor_job(
                seal, self.hass.config.config_dir, self.token
            )
        except (OSError, ValueError):
            return self.async_abort(reason="storage")
        finally:
            self.token = None
        return self.async_create_entry(title=domain, data={
            "repo": self.repo, "domain": domain, "encrypted_token": encrypted
        })


class Releases(config_entries.OptionsFlow):
    task = None
    replace_token = False

    async def async_step_init(self, user_input=None):
        encrypted = self.config_entry.data.get("encrypted_token")
        if not encrypted:
            return await self.async_step_credentials()
        try:
            self.token = await self.hass.async_add_executor_job(
                unseal, self.hass.config.config_dir, encrypted
            )
        except FileNotFoundError:
            return await self.async_step_credentials()
        except PermissionError:
            return self.async_abort(reason="storage")
        except (OSError, ValueError):
            return await self.async_step_credentials()
        return await self.async_step_release()

    async def async_step_credentials(self, user_input=None, *, error=False):
        if user_input is None:
            return self.async_show_form(step_id="credentials", errors={"base": "access"} if error else {}, data_schema=vol.Schema({
                vol.Required("token"): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                )
            }))
        self.token = user_input["token"].strip()
        self.replace_token = True
        return await self.async_step_release()

    async def async_step_release(self, user_input=None):
        data = self.config_entry.data
        if user_input:
            self.tag = user_input["tag"]
            if self.tag not in self.tags:
                return self.async_abort(reason="failed")
            return await self.async_step_download()
        try:
            releases = await fetch(self.hass, {**data, "token": self.token})
        except PermissionError:
            self.token = None
            self.replace_token = False
            return await self.async_step_credentials(error=True)
        except Exception:
            return self.async_abort(reason="connection")
        if self.replace_token:
            try:
                await save_token(self.hass, self.config_entry, self.token)
            except (OSError, ValueError):
                return self.async_abort(reason="storage")
            self.replace_token = False
        self.tags = {r["tag_name"]: r["tag_name"] + (" (Pre-release)" if r["prerelease"] else "")
                     for r in releases}
        if not self.tags:
            return self.async_abort(reason="empty")
        return self.async_show_form(step_id="release", description_placeholders={
            "repo": data["repo"], "domain": data["domain"],
            "last": self.config_entry.options.get("tag", "—")
        }, data_schema=vol.Schema({vol.Required("tag"): vol.In(self.tags)}))

    async def async_step_download(self, user_input=None):
        return self.progress("download", "install", self.download)

    async def download(self):
        try:
            self.content = await fetch(
                self.hass, {**self.config_entry.data, "token": self.token}, self.tag
            )
        finally:
            self.token = None

    async def async_step_install(self, user_input=None):
        return self.progress("install", "success", self.write_files)

    async def write_files(self):
        domain = self.config_entry.data["domain"]
        await self.hass.async_add_executor_job(
            install, self.hass.config.config_dir, domain, self.content
        )
        persistent_notification.async_create(
            self.hass,
            f"{domain} {self.tag} wurde installiert. Bitte Home Assistant neu starten "
            "unter Einstellungen → System → Ein/Aus → Home Assistant neu starten.",
            title="GitHub Private Link · Neustart erforderlich",
            notification_id=f"{DOMAIN}_{domain}",
        )

    async def run_phase(self, work):
        try:
            await work()
        except Exception:
            return False
        return True

    def progress(self, step, following, work):
        if self.task is None:
            self.task = self.hass.async_create_task(self.run_phase(work))
        if not self.task.done():
            return self.async_show_progress(
                step_id=step, progress_action=step, progress_task=self.task,
                description_placeholders={"tag": self.tag},
            )
        ok = self.task.result()
        self.task = None
        return self.async_show_progress_done(next_step_id=following if ok else "failed")

    async def async_step_failed(self, user_input=None):
        return self.async_abort(reason="failed")

    async def async_step_success(self, user_input=None):
        return self.async_create_entry(title="", data={"tag": self.tag})
