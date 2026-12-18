from unittest.mock import Mock

import pytest

from simulator.voice_check import check, test_call as dial


def test_voice_verification():
    client = Mock()
    source = "+12025550123"
    target = "+91" + "9" * 10
    client.incoming_phone_numbers.list.return_value = []
    with pytest.raises(ValueError, match="Source missing"):
        check(client, source, target)
    number = Mock(phone_number=source, capabilities={"voice": False})
    client.incoming_phone_numbers.list.return_value = [number]
    with pytest.raises(ValueError, match="Source found"):
        check(client, source, target)
    number.capabilities = {"Voice": True}
    check(client, source, target)
    client.calls.create.assert_not_called()
    client.calls.create.return_value.status = "completed"
    dial(client, source, target)
    client.calls.create.assert_called_once()
    assert "no emergency" in client.calls.create.call_args.kwargs["twiml"]


def test_keypad_sample():
    client = Mock()
    client.calls.create.return_value.status = "completed"
    dial(client, "+12025550123", "+91" + "9" * 10, trial=True, keypad=True)
    client.calls.create.assert_called_once()
    assert client.calls.create.call_args.kwargs["url"].endswith("/voice_keyboard_input")


def test_shared_trial_number():
    client = Mock()
    source, target = "+12025550123", "+91" + "9" * 10
    check(client, source, target, trial=True)
    client.incoming_phone_numbers.list.assert_not_called()
    client.calls.create.assert_not_called()
    client.calls.create.return_value.status = "completed"
    dial(client, source, target, trial=True)
    client.calls.create.assert_called_once_with(
        to=target, from_=source, url="https://webhooks.twilio.com/v1/Voice/Template/voice_text_to_speech")
