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
        assert flow.token is None
        flow.async_set_unique_id = AsyncMock()
        flow._abort_if_unique_id_configured = Mock()
        result = await flow.async_step_component({"domain": "demo"})
        assert result["data"] == {"domain": "demo", "repo": "a/demo"}
    for fail in (False, True):
        f = cf.Releases()
        f.handler, f.hass = "test", hass
        hass.config_entries = Mock()
        hass.config_entries.async_get_known_entry.return_value = SimpleNamespace(
            data={"repo":"a/demo","domain":"demo","token":"fake"},options={})
        with patch.object(cf,"fetch",AsyncMock(side_effect=[
            [{"tag_name":"v1","prerelease":True}], ValueError() if fail else b"zip"
        ])), patch.object(cf.persistent_notification,"async_create") as notify:
            entry = f.config_entry
            assert (await f.async_step_init())["step_id"] == "init"
            assert (await f.async_step_init({}))["reason"] == "removed"
            clean = hass.config_entries.async_update_entry.call_args.kwargs["data"]
            assert "token" not in clean
            entry.data = clean
            assert (await f.async_step_init())["step_id"] == "credentials"
            form = await f.async_step_credentials({"token":"temporary"})
            assert form["data_schema"]({"tag":"v1"}) == {"tag":"v1"}
            step = await f.async_step_release({"tag":"v1"})
            assert step["progress_action"]=="download"
            await f.task
            assert f.token is None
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


async def check_transport():
    from unittest.mock import MagicMock
    session = MagicMock()
    api = MagicMock(status=302, headers={"Location": "https://codeload.github.com/a/demo/zip/v1"})
    download = MagicMock(status=200)
    download.content.iter_chunked.return_value.__aiter__.return_value = [b"archive"]
    responses = []
    for response in (api, download, api):
        ctx = MagicMock()
        ctx.__aenter__.return_value = response
        responses.append(ctx)
    session.get.side_effect = responses
    with patch.object(cf, "async_get_clientsession", return_value=session):
        data = {"repo": "a/demo", "token": "test-only"}
        assert await cf.fetch(None, data, "v1") == b"archive"
        first, second = session.get.call_args_list
        assert first.args[0].startswith("https://api.github.com/")
        assert first.kwargs["headers"]["Authorization"] == "Bearer test-only"
        assert "test-only" not in repr(second)
        assert not first.kwargs["allow_redirects"] and not second.kwargs["allow_redirects"]
        api.headers["Location"] = "https://codeload.github.com.example.org/archive"
        try:
            await cf.fetch(None, data, "v1")
        except ValueError:
            assert session.get.call_count == 3
        else:
            raise AssertionError("Unexpected redirect accepted")


asyncio.run(check_transport())
