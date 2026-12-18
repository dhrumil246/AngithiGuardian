from unittest.mock import Mock

import pytest

from simulator.voice_check import check, test_call as dial


def test_voice_verification():
    client = Mock()
    source = "+12025550123"
    target = "+91" + "9" * 10
    client.incoming_phone_numbers.list.return_value = [Mock(capabilities={"voice": True})]
    client.outgoing_caller_ids.list.return_value = []
    with pytest.raises(ValueError):
        check(client, source, target)
    client.outgoing_caller_ids.list.return_value = [Mock(phone_number=target)]
    check(client, source, target)
    client.calls.create.assert_not_called()
    client.calls.create.return_value.status = "completed"
    dial(client, source, target)
    client.calls.create.assert_called_once()
    assert "no emergency" in client.calls.create.call_args.kwargs["twiml"]
