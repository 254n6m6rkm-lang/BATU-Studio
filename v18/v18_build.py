"""Model provenance, offline inference tests, and CI benchmark for v18."""
import hashlib
import json
from pathlib import Path
import urllib.request
import wave
import time

MODELS=(
 ("urktv/urktv-separation","urktv-sep-fast-v2.onnx","LICENSE"),
 ("redbaty/ytm-vocal-separator","sep-all-int8.onnx","README.md"),
)

def bundle_vocal_models(stage,fetch,hashfile):
    models=stage/"models"
    notices=stage/"licenses"/"vocal-models"
    notices.mkdir(parents=True,exist_ok=True)
    records=[]
    for repo,filename,notice in MODELS:
        url=f"https://huggingface.co/api/models/{repo}?blobs=true"
        req=urllib.request.Request(url,headers={"User-Agent":"BATU-Studio-build/18"})
        with urllib.request.urlopen(req,timeout=60) as response:
            meta=json.load(response)
        rev=meta["sha"]
        license_name=(meta.get("cardData") or {}).get("license")
        if license_name!="mit" and "license:mit" not in meta.get("tags",[]): raise RuntimeError(f"Model licence not MIT: {repo}")
        sibling=next(x for x in meta["siblings"] if x["rfilename"]==filename)
        lfs=sibling.get("lfs") or {}
        sha=lfs.get("sha256")
        if not sha or len(sha)!=64: raise RuntimeError(f"Missing SHA256 for {filename}")
        base=f"https://huggingface.co/{repo}/resolve/{rev}/"
        dest=fetch(base+filename,models/filename)
        if hashfile(dest)!=sha: raise RuntimeError(f"Model hash mismatch: {filename}")
        fetch(base+notice,notices/(repo.split("/")[0]+"-"+notice))
        if notice!="README.md": fetch(base+"README.md",notices/(repo.split("/")[0]+"-README.md"))
        records.append({"repository":repo,"revision":rev,"file":filename,"sha256":sha,"license":"MIT"})
    (notices/"provenance.json").write_text(json.dumps(records,indent=2),encoding="utf-8")
    print("Bundled both verified model files",flush=True)

def test_vocal(root,wav,temp,run,env):
    engine=root/"vocal"/"BatuVocal.exe"
    run(engine,"--self-test",timeout=120,env=env)
    with wave.open(str(wav),"rb") as f: samples=f.getnframes()
    report=[]
    for mode in ("fast","pro"):
        out=temp/("onnx-"+mode)
        start=time.monotonic()
        run(engine,"--mode",mode,"--models",root/"models","--ffmpeg",root/"bin"/"ffmpeg.exe","--input",wav,"--output",out,timeout=900,env=env)
        elapsed=time.monotonic()-start
        for name in ("vocals.wav","no_vocals.wav"):
            with wave.open(str(out/name),"rb") as r:
                if r.getparams()[:4] != (2,3,44100,samples):
                    raise RuntimeError(f"Invalid stem {mode}/{name}: {r.getparams()}")
        report.append({"mode":mode,"audio_seconds":samples/44100,"wall_seconds":round(elapsed,2)})
    print("ONNX real inference smoke benchmark:",json.dumps(report),flush=True)
