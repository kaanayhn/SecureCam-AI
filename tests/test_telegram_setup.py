from unittest.mock import Mock

import httpx
import pytest

from app.config import TelegramSettings
from app.main import create_app
from app.telegram.sender import BotReply, TelegramAPI
from scripts.configure_telegram import (
    confirm_candidate, discover, private_candidates, require_result, save_candidate,
)


def update(number, *, text="/start", chat_type="private", user_id=None, **fields):
    return {"message": {"from": {"id": number if user_id is None else user_id, "is_bot": False,
                                 "first_name": f"Candidate {number}"},
                        "chat": {"type": chat_type, "id": number}, "text": text, **fields}}


def test_config_reads_only_local_file_and_validates_private_ids(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "222:env-test")
    monkeypatch.setenv("TELEGRAM_USER_ID", "80")
    env.write_text("TELEGRAM_BOT_TOKEN=111:file-test\nTELEGRAM_CHAT_ID=44\n")
    config = TelegramSettings.from_file(env)
    assert config.token == "111:file-test" and config.valid_bot_token and not config.private_destination
    assert TelegramSettings("111:file-test", "44", "44").private_destination
    assert not TelegramSettings("111:file-test", "-44", "-44").private_destination
    assert not TelegramSettings("111:file-test", "1234", "44").private_destination
    assert not TelegramSettings("111:file-test", str(2**52), str(2**52)).private_destination


def test_candidate_filter_and_explicit_selection_with_multiple_users(tmp_path):
    candidates = private_candidates([
        update(44), update(44), update(55, text="/start@test_bot"),
        update(66, user_id=68), update(77, chat_type="group"), update(88, text="hi"),
        update(89, forward_origin={}), update(90, text="/start@other_bot"),
    ], "test_bot")
    assert [x.chat_id for x in candidates] == [44, 55]
    assert confirm_candidate(candidates, prompt=Mock(side_effect=["", "EVET"])) is None
    assert confirm_candidate(candidates, prompt=Mock(side_effect=["1", "NO"])) is None
    selected = confirm_candidate(candidates, prompt=Mock(side_effect=["2", "EVET"]))
    env = tmp_path / ".env"
    original = b"OTHER_SETTING=kept\r\nTELEGRAM_CHAT_ID=\r\nTELEGRAM_USER_ID=\r\n"
    env.write_bytes(original)
    save_candidate(env, selected, original=original)
    new_content = env.read_bytes()
    assert new_content.startswith(original)
    result = TelegramSettings.from_file(env)
    assert result.chat_id == result.user_id == "55"
    with pytest.raises(ValueError, match="değişti"):
        save_candidate(env, candidates[0], original=original)
    with pytest.raises(ValueError, match="korundu"):
        save_candidate(env, candidates[0], original=new_content)


@pytest.mark.anyio
@pytest.mark.parametrize("token", ["", "not-a-token"])
async def test_discovery_rejects_missing_or_malformed_token_before_transport(token, monkeypatch):
    constructor = Mock(side_effect=AssertionError("transport should not be created"))
    monkeypatch.setattr("scripts.configure_telegram.TelegramAPI", constructor)
    with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN"):
        await discover(TelegramSettings(token))
    constructor.assert_not_called()


def test_real_mode_requires_webcam_and_valid_private_config():
    with pytest.raises(ValueError, match="özel alıcı"):
        create_app(webcam_telegram=TelegramSettings("123:token", "11", "11"))
    with pytest.raises(ValueError, match="özel alıcı"):
        create_app(webcam_demo=True, webcam_telegram=TelegramSettings("123:token", "11", "12"))


def test_conflict_error_never_exposes_bot_token_or_response():
    with pytest.raises(ValueError, match="webhook|Webhook") as raised:
        require_result(BotReply(409, False, {"description": "123:secret-test"}), "getUpdates")
    assert "123:secret-test" not in str(raised.value)


@pytest.mark.anyio
async def test_lookup_transport_failures_are_sanitized(caplog):
    def timeout(request):
        raise httpx.ReadTimeout(str(request.url), request=request)

    api = TelegramAPI("123:fixture-token", transport=httpx.MockTransport(timeout))
    try:
        response = await api.request("getMe")
        with pytest.raises(ValueError, match="zaman aşımı") as error:
            require_result(response, "getMe")
        assert "fixture-token" not in str(error.value) + caplog.text
    finally:
        await api.aclose()
