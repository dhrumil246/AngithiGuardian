"""Store Twilio keys and the family call list in a private SSM SecureString for the real call chain.
Read-only Twilio checks first. No calls, no SMS. Run in an interactive terminal from the repository root:
    python -m simulator.setup_voice
"""
import base64
import json
import re
import sys
from getpass import getpass
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import boto3

from simulator.deploy import REGION

PARAMETER = "/angithi/voice"
NUMBER = re.compile(r"\+[1-9][0-9]{7,14}")


def twilio(sid, token, path, **query):
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}{path}" + ("?" + urlencode(query) if query else "")
    auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
    with urlopen(Request(url, headers={"Authorization": "Basic " + auth}), timeout=10) as response:
        return json.loads(response.read())


def tail(number):
    return "..." + number[-4:]


def masked(number):
    return number[:3] + "*" * (len(number) - 7) + number[-4:]


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run from an interactive terminal.")
    print("Angithi Guardian | Family call setup. Keys and numbers are hidden. No calls are placed.")
    sid = getpass("Twilio Account SID (AC...): ").strip()
    if not re.fullmatch("AC[0-9a-fA-F]{32}", sid):
        raise SystemExit("Invalid Account SID.")
    token = getpass("Auth Token: ").strip()
    account = twilio(sid, token, ".json")
    trial = account["type"] == "Trial"
    print("Account:", account["type"], account["status"])
    if account["status"] != "active":
        raise SystemExit("The account is not active.")
    balance = twilio(sid, token, "/Balance.json")
    print("Balance:", balance.get("balance"), balance.get("currency"))

    source = getpass("Twilio number that places the calls (+1...): ").strip()
    owned = twilio(sid, token, "/IncomingPhoneNumbers.json", PhoneNumber=source)["incoming_phone_numbers"]
    if owned and owned[0]["capabilities"].get("voice"):
        print(f"Caller {tail(source)}: owned voice number")
    else:
        print(f"Caller {tail(source)}: NOT an owned voice number. Twilio may refuse calls or custom messages from it.")
        print("Fix: Console > Phone Numbers > Manage > Buy a number (trial accounts get one free).")
        if input("Type CONTINUE to save anyway, or press Enter to stop: ").strip() != "CONTINUE":
            return

    verified = {c["phone_number"] for c in
                twilio(sid, token, "/OutgoingCallerIds.json", PageSize=50)["outgoing_caller_ids"]}
    print(f"Verified caller IDs on account ...{sid[-4:]}: {len(verified)}")
    for number in sorted(verified):
        print("  ", masked(number))
    contacts, missing = [], []
    for default in ("Rahul", "Meera", "Neighbour"):
        name = input(f"Name for contact {len(contacts) + 1} [{default}]: ").strip() or default
        phone = re.sub(r"[\s().-]", "", getpass(f"{name}'s mobile, +countrycode format: "))
        if not NUMBER.fullmatch(phone):
            raise SystemExit("Use +countrycode format, for example +91 followed by ten digits.")
        print(f"  {name} {masked(phone)}: {'verified caller ID' if phone in verified else 'not in the list above'}")
        if phone not in verified:
            missing.append(name)
        contacts.append({"name": name, "phone": phone})
    if trial and missing:
        print("Trial accounts can only call verified numbers. Not verified:", ", ".join(missing))
        print("Add them under Console > Phone Numbers > Manage > Verified Caller IDs, then rerun.")
        return

    print(f"Calls go in this order: {' > '.join(c['name'] for c in contacts)}. At most 3 calls per run, 15 per day.")
    if input(f"Type SAVE to store this in SSM {PARAMETER} ({REGION}): ").strip() != "SAVE":
        print("Nothing saved.")
        return
    ssm = boto3.Session(profile_name="angithi", region_name=REGION).client("ssm")
    ssm.put_parameter(Name=PARAMETER, Type="SecureString", Overwrite=True,
                      Description="Angithi Guardian Twilio keys and family call list",
                      Value=json.dumps({"sid": sid, "token": token, "from": source, "contacts": contacts}))
    print("Saved. Nothing calls anyone until the stack is deployed with --calls twilio.")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as exc:
        sys.exit(f"Twilio refused the request (HTTP {exc.code}). Check the SID and token.")
    except KeyboardInterrupt:
        sys.exit("Cancelled.")
