"""Generate short narration cues with Amazon Polly. Cache clips for offline editing."""
from pathlib import Path
import boto3

lines = {
    "opening":"In Delhi, four people died after a family went to sleep with a coal brazier burning in their room.",
    "problem":"Carbon monoxide has no smell. What happens if nobody wakes up? Watch one simulated night with Angithi Guardian.",
    "Baseline":"A simulator sends raw readings to AWS, once a second.",
    "Watch":"The signal rises. Watch turns yellow.",
    "afterAct":"Our model opens the vent and starts the fan.",
    "response":"A family member answered on a second screen.",
    "returnRecovery":"The signal falls in our script. These are raw sensor values, so we cannot infer a safe concentration.",
    "returnBaseline":"Now the publisher stops.",
    "receipt":"This is the actual Dynamo D B record. Our simulated call and the family's response share one timestamped entry.",
    "offline":"After fifteen seconds of silence, the dashboard flags the missing signal.",
    "architecture":"IoT Core delivers each message to Lambda. Valid readings reach Dynamo D B. Cognito protects the dashboard on Amplify.",
    "close":"We compiled the ESP thirty two firmware. Calibration, physical room controls and real calls still need testing. This is a prototype."
}
polly=boto3.Session(profile_name="angithi",region_name="ap-south-1").client("polly")
for key,text in lines.items():
    path=Path("build")/(key+".mp3")
    if not path.exists():
        result=polly.synthesize_speech(Text=text,OutputFormat="mp3",Engine="neural",VoiceId="Kajal",LanguageCode="en-IN")
        path.write_bytes(result["AudioStream"].read())
