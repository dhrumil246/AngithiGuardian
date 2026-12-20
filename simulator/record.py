"""Record the actual dashboard in one take. No credentials appear in the capture."""
import argparse
import json
import os
import time
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright

BUILD = Path("build")
BUILD.mkdir(exist_ok=True)
parser = argparse.ArgumentParser()
parser.add_argument("--aws", action="store_true")
args = parser.parse_args()
live = args.aws
url = os.environ.get("DEMO_URL","http://localhost:5173")
if live and url.rstrip("/") != json.loads(Path(".local/hosting.json").read_text())["origin"].rstrip("/"):
    raise SystemExit("Expected the configured Amplify origin")
marks = {}
def mark(key):
    marks[key] = round(time.monotonic()-started,2)
    print(key, marks[key], flush=True)
    Path("build/marks.json").write_text(json.dumps(marks))
source = "AWS Mumbai" if live else "Local rehearsal · AWS emulated"


def slate(page, kicker, title, copy, footer):
    page.evaluate("""([k,t,c,f]) => {
      const slide = document.createElement('div')
      slide.id = 'slate'
      slide.style.cssText = 'position:fixed;z-index:9999;inset:0;padding:9% 11%;background:radial-gradient(ellipse at 86% 90%,#492b28,transparent 60%),#12121c;color:#ffede0;display:flex;flex-direction:column;justify-content:center;gap:34px'
      for (const [value,style] of [[k,'color:#91ded6;font:600 21px system-ui;letter-spacing:.15em;text-transform:uppercase'],[t,'font:76px/1.06 Georgia;max-width:1050px'],[c,'font:30px/1.5 system-ui;max-width:1020px'],[f,'color:#dec7b8;font:19px/1.6 system-ui']]){
        const el=document.createElement('div');el.style.cssText=style;el.textContent=value;slide.appendChild(el)
      }
      document.querySelector('#slate')?.remove()
      document.body.appendChild(slide)
    }""", [kicker,title,copy,footer])


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    viewer = browser.new_context(viewport={"width":390,"height":844})
    family = viewer.new_page()
    family.goto(url, wait_until="domcontentloaded")
    if live:
        family.locator('[name=email]').fill("demo@example.invalid")
        family.locator('[name=password]').fill(Path(".local/demo-password").read_text().strip())
        family.locator("form button").click()
        family.get_by_text("Sign out",exact=True).wait_for()
    else:
        family.get_by_text("Local simulation", exact=True).wait_for()
    screen = browser.new_context(viewport={"width":1536,"height":864},
                                 storage_state=viewer.storage_state(),
                                 record_video_dir="build",record_video_size={"width":1536,"height":864})
    started = time.monotonic()
    page = screen.new_page()
    page.goto(url, wait_until="domcontentloaded")
    page.add_style_tag(content=".raw-view{padding-top:18px}.raw-note{margin:4px 0 12px}.night{gap:10px}.night-grid{margin:12px 0}.raw-events{display:none}")
    mark("opening")
    slate(page,"Delhi   /   January 2024","A family went to sleep with an angithi burning.",
          "Four people died in Alipur. Police reported that the doors and windows were shut.",
          "Source    The Indian Express    ·    14 January 2024    ·    Alipur, Delhi")
    page.wait_for_timeout(8500)
    mark("problem")
    slate(page,"Angithi Guardian   /   WinterHacks","What if nobody wakes up?",
          "Follow one simulated night. Watch the room respond, then see a family member answer from a second screen.",
          source+"    ·    Raw MQ-7 ADC    ·    No gas exposure or real phone calls")
    page.wait_for_timeout(8000)
    if live:
        family.get_by_text("Run the night · no calls", exact=True).click()
        family.get_by_text("Scripted night started. No phones will ring.", exact=True).wait_for(timeout=16000)
    else:
        family.get_by_text("Run the night", exact=True).click()
    page.wait_for_timeout(1500)
    page.evaluate("document.querySelector('#slate').remove()")
    for stage in ("Baseline","Watch","Act","Call"):
        page.locator(f'[data-stage="{stage}"]').wait_for(timeout=16000)
        mark(stage)
    family.get_by_text("Press 1 to answer",exact=True).wait_for(timeout=5000)
    page.wait_for_timeout(2500)
    phone=family.screenshot(path="build/family.png")
    page.evaluate("""src=>{
      const panel=document.createElement('div');panel.id='mobile'
      panel.style.cssText='position:fixed;inset:0 0 0 51%;background:#12121cf7;z-index:1000;display:flex;align-items:center;justify-content:center;gap:36px;color:#fff;font:24px/1.5 system-ui'
      panel.innerHTML='<img style="border:5px solid #686473;border-radius:32px;height:88%"><div>SECOND SCREEN<br>Family view<br><br>Simulated call<br>↓<br>Press 1</div>'
      panel.querySelector('img').src=src;document.body.append(panel)
    }""","data:image/png;base64,"+base64.b64encode(phone).decode())
    page.wait_for_timeout(3700)
    family.get_by_text("Press 1 to answer",exact=True).click()
    page.get_by_text("Family acknowledged",exact=True).wait_for(timeout=6500)
    page.evaluate("document.querySelector('#mobile').remove()")
    mark("response")
    page.screenshot(path="build/answered.png")
    for stage in ("Recovery","Baseline"):
        page.locator(f'[data-stage="{stage}"]').wait_for(timeout=17000)
        mark("return"+stage)
    page.wait_for_timeout(3500)
    if live:
        import boto3
        from boto3.dynamodb.conditions import Key
        table=boto3.Session(profile_name="angithi",region_name="ap-south-1").resource("dynamodb").Table(json.loads(Path(".local/stack.json").read_text())["TableName"])
        rows=table.query(KeyConditionExpression=Key("deviceId").eq("device-001"),ScanIndexForward=False,Limit=49,ConsistentRead=True)["Items"]
        receipt=next(r for r in rows if "acknowledgedAt" in r and r.get("mode") == "simulated" and r.get("callMode") == "fake")
        mark("receipt")
        slate(page,"Live DynamoDB query   /   ap-south-1","The family response is stored.",
              "device-001    ·    Simulated Call    ·    Raw ADC "+str(receipt["rawAdc"]),
              "Sample   "+receipt["timestamp"]+"     /     Stored   "+receipt["receivedAt"]+"     /     Answered   "+receipt["acknowledgedAt"])
        Path("build/receipt.json").write_text(json.dumps(receipt,default=int))
        page.wait_for_timeout(8000)
        page.evaluate("document.querySelector('#slate').remove()")
    page.get_by_text("No recent signal",exact=True).wait_for(timeout=30000)
    mark("offline")
    page.wait_for_timeout(5800)
    mark("architecture")
    slate(page,source,"One sample, end to end.",
          "MQTT over TLS → IoT Core → Lambda → DynamoDB. A Cognito-protected API serves history and records the family response.",
          "Authenticated AWS run" if live else "Local test    ·    Rule envelope and DynamoDB emulated    ·    Local data only")
    page.wait_for_timeout(9500)
    mark("close")
    slate(page,"Angithi Guardian   /   Prototype","The next test belongs in a lab.",
          "The MQ-2 reports a raw signal. Measuring carbon monoxide requires suitable sensing hardware and calibration.",
          "Never use this prototype for life safety. Use a certified carbon monoxide alarm.")
    page.wait_for_timeout(8500)
    video=page.video
    screen.close()
    video.save_as("build/take.webm")
    video.delete()
    browser.close()
    print("Captured",source)
