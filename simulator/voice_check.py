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


def check(client, source, target):
    if not re.fullmatch(r"[+]1[0-9]{10}", source) or not re.fullmatch(r"[+]91[6-9][0-9]{9}", target):
        raise ValueError("Expected a US source and an Indian mobile in international format.")
    numbers = client.incoming_phone_numbers.list(phone_number=source, limit=1)
    if not numbers or not numbers[0].capabilities.get("voice"):
        raise ValueError("Source not found or Voice disabled. Check Twilio Active Numbers.")
    recipients = client.outgoing_caller_ids.list(phone_number=target, limit=1)
    if not any(x.phone_number == target for x in recipients):
        raise ValueError("Recipient not found in verified caller IDs. Check the trial recipient list.")


def test_call(client, source, target):
    response = VoiceResponse()
    response.say("Angithi Guardian. This is a test call only. There is no emergency. Thank you.")
    response.hangup()
    call = client.calls.create(to=target, from_=source, twiml=str(response),
                               timeout=20, time_limit=30)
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
    check(client, source, target)
    print("Voice number and verified recipient found. India routing still requires a live test.")
    print(f"One English test call from +1...{source[-4:]} to +91...{target[-4:]}.")
    print("Uses trial minutes or billable usage. No other calls, SMS or retries.")
    if input("Type CALL for one consented test or press Enter to exit: ").strip() == "CALL":
        test_call(client, source, target)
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
