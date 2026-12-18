import json
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from twilio.http.response import Response
from twilio.rest import Client

import pytest

from simulator.voice_check import check, test_call as dial
from simulator.voice_check import inspect_last, KEYPAD_URL


def test_inspect_only(capsys):
    client = Mock()
    client.calls.list.return_value = [Mock(start_time=None, end_time=None, status="completed")]
    client.calls.return_value.events.list.return_value = [
        Mock(request={"url": KEYPAD_URL}, response={}),
        Mock(request={"parameters":{"digits":"1","private":"secret"}},
             response={"response_body":"Upgrade your account"})]
    inspect_last(client, "source", "target")
    out = capsys.readouterr().out
    assert "confirmed" in out and "present" in out and "secret" not in out
    client.calls.create.assert_not_called()


def test_wait_before_reading_events(capsys):
    client = Mock()
    client.calls.list.return_value = [Mock(start_time=None, end_time=datetime.now(timezone.utc),
                                           status="completed")]
    client.calls.return_value.events.list.return_value = []
    with patch("simulator.voice_check.time.sleep") as wait:
        inspect_last(client, "source", "target")
    assert 900 < wait.call_args.args[0] <= 905
    assert "no events" in capsys.readouterr().out
    client.calls.create.assert_not_called()


def test_read_only_sdk_path(capsys):
    client = Client("AC" + "0"*32, "fake")
    calls = {"calls":[{"sid":"CA"+"0"*32, "status":"completed",
                       "end_time":"Tue, 11 Aug 2020 17:44:08 +0000"}]}
    events = {"events":[{"request":{"url":KEYPAD_URL, "parameters":None}},
                        {"request":{"parameters":{"digits":"1"}}, "response":None}]}
    with patch.object(client.http_client, "request", side_effect=[
            Response(200,json.dumps(body)) for body in (calls,events)]) as http:
        inspect_last(client, "source", "target")
    assert "confirmed" in capsys.readouterr().out
    assert http.call_count == 2
    assert all(c.args[0] == "GET" for c in http.call_args_list)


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
