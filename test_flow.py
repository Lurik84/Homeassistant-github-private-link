"""Run with Home Assistant 2024.12.5 installed."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from custom_components.github_private_link import config_flow as cf


async def test():
    hass = SimpleNamespace(async_create_task=asyncio.create_task,
                           config=SimpleNamespace(config_dir="/config"),
                           async_add_executor_job=AsyncMock())
    flow = cf.PrivateLinkFlow()
    flow.hass, flow.handler = hass, cf.DOMAIN
    with patch.object(cf, "github", AsyncMock(side_effect=[
        [{"private": True, "full_name":"a/demo"}, {"private":True,"full_name":"b/demo"}],
        [{"type":"dir","name":"demo"}]
    ])):
        assert (await flow.async_step_user({"base":"https://github.com/a","token":"fake"}))["step_id"]=="repository"
        assert flow.repos == ["a/demo"]
        assert (await flow.async_step_repository({"repo":"a/demo"}))["step_id"]=="component"
        assert flow.domains == ["demo"]
    for fail in (False, True):
        f = cf.Releases()
        f.handler, f.hass = "test", hass
        hass.config_entries = Mock()
        hass.config_entries.async_get_known_entry.return_value = SimpleNamespace(
            data={"repo":"a/demo","domain":"demo","token":"fake"},options={})
        with patch.object(cf,"fetch",AsyncMock(side_effect=[
            [{"tag_name":"v1","prerelease":True}], ValueError() if fail else b"zip"
        ])), patch.object(cf.persistent_notification,"async_create") as notify:
            form = await f.async_step_init()
            assert form["data_schema"]({"tag":"v1"}) == {"tag":"v1"}
            step = await f.async_step_init({"tag":"v1"})
            assert step["progress_action"]=="download"
            await f.task
            assert (await f.async_step_download())["step_id"] == ("failed" if fail else "install")
            if fail:
                notify.assert_not_called()
                continue
            assert (await f.async_step_install())["progress_action"]=="install"
            await f.task
            assert (await f.async_step_install())["step_id"]=="success"
            assert "neu starten" in notify.call_args.args[1]
            assert (await f.async_step_success())["data"]=={"tag":"v1"}


asyncio.run(test())
