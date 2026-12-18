"""Interactive trial check. No API secrets on disk, no automatic calls."""
import json
import re
import sys
import time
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


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run from an interactive terminal.")
    print("Angithi Guardian | Twilio trial check")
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
        if keypad:
            print("Twilio keypad sample. Follow the spoken instructions. No AWS acknowledgement is recorded.")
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
    except (Exception, KeyboardInterrupt):
        sys.exit("Stopped. Check Twilio Voice logs before trying again.")
