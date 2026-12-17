"""Mix AWS Polly narration and the Hindi alert clips with the captured browser session."""
import json
import subprocess
from pathlib import Path

marks=json.loads(Path("build/marks.json").read_text())
marks["afterAct"]=marks["Act"]+5
args=["ffmpeg","-hide_banner","-loglevel","error","-y","-i","build/take.webm"]
filters=[]
names=[]
for i,(cue,sec) in enumerate(marks.items(),1):
    path=Path("web/public/"+cue.lower()+".mp3") if cue in ("Act","Call") else Path("build/"+cue+".mp3")
    args+=["-i",str(path)]
    name=f"[clip{i}]"
    speed=1.15 if cue in ("close","problem","response") else 1.02
    filters.append(f"[{i}:a]aresample=48000,atempo={speed},adelay={int((sec+.12)*1000)}:all=1"+name)
    names.append(name)
filters.append("".join(names)+f"amix=inputs={len(names)}:normalize=0,alimiter=limit=0.92,apad[a]")
args+=["-filter_complex",";".join(filters),"-map","0:v","-map","[a]","-c:v","libx264","-threads","4","-crf","16","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart","build/Angithi-Guardian.mp4"]
args[-1:-1]=["-ss",str(marks["opening"]+.12),"-t",str(marks["close"]+8.2-marks["opening"])]
subprocess.run(args,check=True)
