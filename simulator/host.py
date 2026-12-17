"""Publish only the built dashboard. Keep account credentials off the site."""
import io
import json
import time
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

import boto3

from simulator.deploy import REGION, STACK, CONFIG, deploy

session = boto3.Session(profile_name="angithi", region_name=REGION)
amplify = session.client("amplify")
state = CONFIG / "hosting.json"
if not state.exists():
    app = amplify.create_app(name=STACK, platform="WEB", tags={"Project":"AngithiGuardianMQ7"})["app"]
    state.write_text(json.dumps({"appId":app["appId"],"origin":"https://demo."+app["defaultDomain"]}))
host = json.loads(state.read_text())
branch = dict(appId=host["appId"], branchName="demo")
if not amplify.list_branches(appId=host["appId"])["branches"]:
    amplify.create_branch(**branch, stage="DEVELOPMENT", enableAutoBuild=False)
print("Origin",host["origin"],flush=True)
deploy(session,host["origin"])
folder = Path("web/dist")
assert (folder/"index.html").exists()
zipdata = io.BytesIO()
with zipfile.ZipFile(zipdata, "w", zipfile.ZIP_DEFLATED) as archive:
    for p in folder.rglob("*"):
        if p.is_file():
            assert p.suffix in (".js",".css",".html",".png",".svg",".mp3",".webmanifest")
            assert (CONFIG/"demo-password").read_bytes() not in p.read_bytes()
            archive.write(p,p.relative_to(folder))
job = amplify.create_deployment(**branch)
with urlopen(Request(job["zipUploadUrl"], data=zipdata.getvalue(),method="PUT",
                     headers={"Content-Type":"application/zip"}),timeout=60) as response:
    assert response.status==200
amplify.start_deployment(**branch,jobId=job["jobId"])
for _ in range(75):
    status = amplify.get_job(**branch,jobId=job["jobId"])["job"]["summary"]["status"]
    if status in ("FAILED","CANCELLED","SUCCEED"):
        break
    time.sleep(4)
print("Deployment",status)
assert status=="SUCCEED"
