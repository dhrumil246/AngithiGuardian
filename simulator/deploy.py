"""Deploy the SAM template, with Lambda code zipped to a private S3 bucket, and provision one demo client.
Run from the repository root. All generated credentials stay in .local.
"""
import argparse
import hashlib
import io
import json
import secrets
import zipfile
from pathlib import Path
from urllib.request import urlopen

import boto3
from botocore.exceptions import ClientError
from samtranslator.yaml_helper import yaml_parse

from simulator.publish_simulated_readings import CONFIG, THING

STACK = "angithi-raw"
REGION = "ap-south-1"
USER = "demo@example.invalid"


def package(session):
    """Zip backend/raw into a private S3 bucket. Content-addressed, so unchanged code is not re-uploaded."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(Path("backend/raw").glob("*.py")):
            info = zipfile.ZipInfo(path.name, date_time=(2020, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
    body = data.getvalue()
    account = session.client("sts").get_caller_identity()["Account"]
    bucket, key = f"angithi-raw-code-{account}-{REGION}", f"raw-{hashlib.sha256(body).hexdigest()[:20]}.zip"
    s3 = session.client("s3")
    try:
        s3.head_bucket(Bucket=bucket, ExpectedBucketOwner=account)
    except ClientError:
        s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": REGION})
        s3.put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration=dict(
            BlockPublicAcls=True, IgnorePublicAcls=True, BlockPublicPolicy=True, RestrictPublicBuckets=True))
        s3.put_bucket_tagging(Bucket=bucket, Tagging={"TagSet": [{"Key": "Project", "Value": "AngithiGuardianMQ7"}]})
    s3.put_object(Bucket=bucket, Key=key, Body=body, ExpectedBucketOwner=account)
    return bucket, key


def template(bucket="build-bucket", key="raw.zip"):
    doc = yaml_parse(Path("backend/raw.yaml").read_text(encoding="utf8"))
    doc["Globals"]["Function"]["CodeUri"] = {"Bucket": bucket, "Key": key}
    return doc


def deploy(session, origin, calls="fake"):
    cf = session.client("cloudformation")
    spec = dict(StackName=STACK, TemplateBody=json.dumps(template(*package(session))), Capabilities=["CAPABILITY_IAM","CAPABILITY_AUTO_EXPAND"],
                Parameters=[dict(ParameterKey="AllowedOrigin", ParameterValue=origin),
                            dict(ParameterKey="CallMode", ParameterValue=calls)])
    try:
        cf.create_stack(**spec, Tags=[dict(Key="Project", Value="AngithiGuardianMQ7")])
        action = "stack_create_complete"
    except cf.exceptions.AlreadyExistsException:
        current = cf.describe_stacks(StackName=STACK)["Stacks"][0]
        if {"Key":"Project", "Value":"AngithiGuardianMQ7"} not in current.get("Tags", []):
            raise RuntimeError("Stack name already in use outside this deployment")
        action = "stack_update_complete"
        try:
            cf.update_stack(**spec)
        except ClientError as err:
            if "No updates are to be performed" not in str(err):
                raise
            action = None
    if action:
        print("Waiting for", action, flush=True)
        cf.get_waiter(action).wait(StackName=STACK, WaiterConfig={"Delay": 6, "MaxAttempts": 150})
    stack = cf.describe_stacks(StackName=STACK)["Stacks"][0]
    return {item["OutputKey"]: item["OutputValue"] for item in stack["Outputs"]}


def provision(session, outputs):
    CONFIG.mkdir(exist_ok=True, mode=0o700)
    iot = session.client("iot")
    path = CONFIG / "certificate-arn"
    if not path.exists():
        if any((CONFIG / f).exists() for f in ("device.key", "device.pem", "endpoint")):
            raise RuntimeError("Device files already exist. Refusing to replace them.")
        cert = iot.create_keys_and_certificate(setAsActive=False)
        (CONFIG / "device.key").write_text(cert["keyPair"]["PrivateKey"])
        (CONFIG / "device.pem").write_text(cert["certificatePem"])
        path.write_text(cert["certificateArn"])
    arn = path.read_text().strip()
    iot.attach_policy(policyName=outputs["DevicePolicyName"], target=arn)
    iot.attach_thing_principal(thingName=THING, principal=arn)
    iot.update_certificate(certificateId=arn.split("/")[-1], newStatus="ACTIVE")
    (CONFIG / "endpoint").write_text(iot.describe_endpoint(endpointType="iot:Data-ATS")["endpointAddress"])
    with urlopen("https://www.amazontrust.com/repository/AmazonRootCA1.pem", timeout=20) as response:
        (CONFIG / "ca.pem").write_bytes(response.read())
    cognito = session.client("cognito-idp")
    pool = outputs["UserPoolId"]
    account = dict(UserPoolId=pool, Username=USER)
    password = CONFIG / "demo-password"
    if not password.exists():
        password.write_text(secrets.token_urlsafe(24) + "aB2!")
    try:
        cognito.admin_create_user(**account, MessageAction="SUPPRESS")
    except cognito.exceptions.UsernameExistsException:
        cognito.admin_get_user(**account)
        if not (CONFIG / "stack.json").exists():
            raise RuntimeError("Existing user. Refusing to reset credentials.")
    cognito.admin_set_user_password(**account, Password=password.read_text().strip(), Permanent=True)
    (CONFIG / "stack.json").write_text(json.dumps(outputs, indent=2))
    env = Path("web/.env.mq7.local")
    env.write_text("".join(f"VITE_{key}={outputs[name]}\n" for key, name in [
        ("API_URL","ApiUrl"),("USER_POOL_ID","UserPoolId"),("USER_POOL_CLIENT_ID","UserPoolClientId")]))
    print("Device and dashboard provisioned. No email sent.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="angithi")
    parser.add_argument("--origin", default="http://localhost:5173")
    parser.add_argument("--calls", choices=["off", "fake", "twilio"], default="fake",
                        help="twilio places real calls. Run simulator.setup_voice first.")
    args = parser.parse_args()
    aws = boto3.Session(profile_name=args.profile, region_name=REGION)
    aws.client("sts").get_caller_identity()
    provision(aws, deploy(aws, args.origin, args.calls))
