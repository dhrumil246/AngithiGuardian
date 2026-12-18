"""Interactive trial check. No API secrets on disk, no automatic calls."""
import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from getpass import getpass
from pathlib import Path

from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse

SETTINGS = Path(__file__).resolve().parents[1] / ".local" / "twilio-test.json"
TRIAL_URL = "https://webhooks.twilio.com/v1/Voice/Template/voice_text_to_speech"
KEYPAD_URL = "https://webhooks.twilio.com/v1/Voice/Template/voice_keyboard_input"


def check(client, source, target, trial=False):
    if not re.fullmatch(r"[+][1-9][0-9]{7,14}", source) or source.startswith("+91") or not re.fullmatch(r"[+]91[6-9][0-9]{9}", target):
        raise ValueError("Expected an international non-Indian source and an Indian mobile in +countrycode format.")
    if trial:
        # Shared Voice trial numbers need not appear in the account's owned inventory.
        # The caller confirms the Console pair below. Twilio enforces recipient verification.
        return
    numbers = client.incoming_phone_numbers.list(phone_number=source, limit=1)
    if not numbers or numbers[0].phone_number != source:
        raise ValueError("Source missing from this account. Check the selected project and Active Numbers.")
    capabilities = numbers[0].capabilities or {}
    if capabilities.get("voice", capabilities.get("Voice")) is not True:
        raise ValueError("Source found, but Voice capability is disabled or missing.")


def test_call(client, source, target, trial=False, keypad=False):
    response = VoiceResponse()
    response.say("Angithi Guardian. This is a test call only. There is no emergency. Thank you.")
    response.hangup()
    instructions = ({"url": KEYPAD_URL if keypad else TRIAL_URL} if trial else
                    {"twiml": str(response), "timeout": 20, "time_limit": 30})
    call = client.calls.create(to=target, from_=source, **instructions)
    status = call.status
    for _ in range(25):
        print("Twilio status:", status)
        if status not in ("queued", "ringing", "in-progress", "initiated"):
            return
        time.sleep(2)
        status = client.calls(call.sid).fetch().status
    print("Check Twilio Voice logs for the final result. No retry will be made.")


def _fields(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def inspect_last(client, source, target):
    calls = client.calls.list(to=target, from_=source, limit=1)
    if not calls:
        print("No matching call. Check the Voice From number in Twilio Console.")
        return
    call = calls[0]
    print("Last matching call:", call.start_time, call.status)
    if call.status != "completed":
        print("The latest call is not marked completed. No events requested.")
        return
    if call.end_time:
        ready = call.end_time + timedelta(minutes=15, seconds=5)
        remaining = (ready - datetime.now(timezone.utc)).total_seconds()
        if remaining > 0:
            print("Twilio's 15-minute delay is still active. Checking automatically at",
                  ready.astimezone().strftime("%H:%M:%S %Z"), flush=True)
            time.sleep(remaining)
    try:
        events = client.calls(call.sid).events.list(limit=30)
    except TwilioRestException:
        raise
    except Exception as exc:
        sys.exit(f"Call Events lookup failed ({type(exc).__name__}). Open this call in Twilio Console > Request Inspector.")
    if not events:
        print("Twilio returned no events. Digit receipt is inconclusive. Check the call's Request Inspector.")
        return
    requests = [_fields(event.request) for event in events]
    if not any(KEYPAD_URL in (str(req.get("url", "")).split("?")[0], _fields(req.get("parameters")).get("url"))
               for req in requests):
        print("Keypad template not visible in these events. Result inconclusive.")
        return
    one = any(str(_fields(req.get("parameters")).get("digits", "")) == "1" for req in requests)
    upgrade = any("upgrade" in str(_fields(event.response).get("response_body", "")).lower()
                  for event in events)
    print("Digit 1 in request parameters:", "confirmed" if one else "not visible")
    print("Upgrade wording in a response:", "present" if upgrade else "not visible")
    print("This trial template has no Angithi Guardian acknowledgement callback.")


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run from an interactive terminal.")
    inspect_only = sys.argv[1:] == ["--inspect"]
    if sys.argv[1:] and not inspect_only:
        raise SystemExit("Usage: python -m simulator.voice_check [--inspect]")
    print("Angithi Guardian | Read-only Twilio log check. No calls." if inspect_only
          else "Angithi Guardian | Twilio trial check")
    print("Use live credentials from console.twilio.com. Both entries are hidden.")
    if SETTINGS.exists():
        data = json.loads(SETTINGS.read_text(encoding="utf-8-sig"))
        source, target = data["from"], data["to"]
    else:
        source = getpass("US Twilio number (+1...): ").strip()
        target = getpass("Your verified mobile (+91...): ").strip()
    sid = getpass("Account SID (AC...): ").strip()
    if not re.fullmatch("AC[0-9A-Fa-f]{32}", sid):
        raise ValueError("Invalid account SID.")
    token = getpass("Auth Token: ").strip()
    if not token:
        raise ValueError("Missing token.")
    client = Client(sid, token)
    if inspect_only:
        inspect_last(client, source, target)
        return
    account = client.api.accounts(sid).fetch()
    if account.status != "active" or account.type not in ("Trial", "Full"):
        raise ValueError("Check the active account and trial status in Twilio Console.")
    trial = account.type == "Trial"
    keypad = False
    print("Authenticated account type:", account.type)
    if trial:
        print(f"In Twilio Console > Try out Voice > Start a call, select verified mobile ending {target[-4:]}.")
        print("Check the From number in the displayed API request. Do not click the Console call button.")
        print(f"Enter SAME if From ends in {source[-4:]} and matches your configured number.")
        entered = getpass("Or enter the exact Voice From number (+countrycode). Enter alone cancels: ").strip()
        if not entered:
            return
        if entered != "SAME":
            source = entered
        sample = input("Trial sample: 1 for speech, 2 for keypad, Enter to cancel: ").strip()
        if sample not in ("1", "2"):
            return
        keypad = sample == "2"
        print("If the trial announcement asks for any key, press one digit and wait for the next prompt.")
        if keypad:
            print("For the second prompt, enter the requested digits separately. No AWS acknowledgement is recorded.")
        else:
            print("Twilio text-to-speech sample.")
    check(client, source, target, trial=trial)
    print(f"One test call from ...{source[-4:]} to +91...{target[-4:]}.")
    print("Uses trial minutes or billable usage. No other calls, SMS or retries.")
    if input("Type CALL for one consented test or press Enter to exit: ").strip() == "CALL":
        test_call(client, source, target, trial=trial, keypad=keypad)
    else:
        print("No call requested.")


if __name__ == "__main__":
    try:
        main()
    except TwilioRestException as exc:
        sys.exit(f"Twilio error {exc.code}, HTTP {exc.status}. Check the Twilio Console logs.")
    except ValueError as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        sys.exit("Cancelled.")
    except Exception as exc:
        sys.exit(f"Twilio utility failed ({type(exc).__name__}). Check Voice logs before retrying.")
