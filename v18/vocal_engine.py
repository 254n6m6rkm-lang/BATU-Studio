"""Offline two-stem ONNX inference. No Torch import, no runtime downloads."""
import argparse
import os
from pathlib import Path
import subprocess
import time
import tempfile
import wave
import numpy as np

RATE = 44100
SPECS = {
    "fast": ("urktv-sep-fast-v2.onnx", 6144, 1024, 2048, 256, False),
    "pro": ("sep-all-int8.onnx", 2048, 441, 1025, 801, True),
}

def stft(x, nfft, hop):
    win = np.hanning(nfft + 1)[:-1].astype(np.float32)
    padded = np.pad(x, ((0, 0), (nfft//2, nfft//2)), mode="reflect")
    frames = np.lib.stride_tricks.sliding_window_view(padded, nfft, axis=1)[:, ::hop, :]
    return np.fft.rfft(frames * win, axis=-1).transpose(0, 2, 1).astype(np.complex64)

def istft(spec, nfft, hop, length):
    win = np.hanning(nfft + 1)[:-1].astype(np.float32)
    frames = np.fft.irfft(spec.transpose(0, 2, 1), n=nfft, axis=-1).astype(np.float32)
    total = (frames.shape[1]-1)*hop+nfft
    out = np.zeros((2, total), np.float32)
    norm = np.zeros(total, np.float32)
    for i in range(frames.shape[1]):
        start = i*hop
        out[:, start:start+nfft] += frames[:, i] * win
        norm[start:start+nfft] += win**2
    out /= np.maximum(norm, 1e-8)
    return out[:, nfft//2:nfft//2+length]

def planes(spec):
    return np.stack((spec[0].real, spec[0].imag, spec[1].real, spec[1].imag))[None].astype(np.float32)

def complex_planes(x):
    return np.stack((x[0,0]+1j*x[0,1], x[0,2]+1j*x[0,3])).astype(np.complex64)

def save_pcm24(path, samples, gain):
    with wave.open(str(path), "wb") as w:
        w.setparams((2,3,RATE,0,"NONE","not compressed"))
        for pos in range(0, samples.shape[1], 65536):
            block = samples[:,pos:pos+65536].T
            pcm = np.ascontiguousarray(np.clip(np.rint(block.astype(np.float64)*gain*8388608), -8388608, 8388607), dtype="<i4")
            w.writeframesraw(pcm.view(np.uint8).reshape(-1,4)[:,:3].tobytes())

def self_test():
    rng = np.random.default_rng(42)
    for mode, (_, nfft, hop, bins, frames, mask) in SPECS.items():
        length = hop*(frames-1)
        x = rng.normal(0,0.1,(2,length)).astype(np.float32)
        s = stft(x,nfft,hop)
        assert s.shape == (2,nfft//2+1,frames)
        assert np.max(np.abs(complex_planes(planes(s))-s)) < 1e-5
        restored = istft(s,nfft,hop,length)
        assert np.max(np.abs(restored-x)) < 2e-6
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"out.wav"
            save_pcm24(p,x,1)
            with wave.open(str(p),"rb") as w:
                assert w.getparams()[:4] == (2,3,RATE,length)
                raw = np.frombuffer(w.readframes(1), dtype=np.uint8)
                vals = [int.from_bytes(raw[i:i+3].tobytes(),"little",signed=True)/8388608 for i in (0,3)]
                assert np.max(np.abs(np.array(vals)-x[:,0])) < 2e-7
        print("DSP/PCM24 test passed:",mode,flush=True)

def separate(args):
    import onnxruntime as ort
    filename, nfft, hop, bins, frames, is_mask = SPECS[args.mode]
    model = args.models / filename
    if not model.is_file(): raise FileNotFoundError(model)
    if not args.ffmpeg.is_file(): raise FileNotFoundError(args.ffmpeg)
    start = time.perf_counter()
    print("PROGRESS 0",flush=True)
    raw = subprocess.check_output([str(args.ffmpeg), "-v","error","-nostdin","-i",str(args.input),"-vn","-ac","2","-ar",str(RATE),"-f","f32le","pipe:1"], creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    x = np.frombuffer(raw,dtype="<f4").reshape(-1,2).T.copy()
    del raw
    n = x.shape[1]
    if n < 1 or not np.isfinite(x).all(): raise ValueError("Invalid input audio")
    if args.preview: x=x[:,:min(n,15*RATE)]; n=x.shape[1]
    config=ort.SessionOptions()
    config.intra_op_num_threads=max(1,min(8,(os.cpu_count() or 2)//2))
    config.inter_op_num_threads=1
    config.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    session=ort.InferenceSession(str(model),sess_options=config,providers=["CPUExecutionProvider"])
    input_name=session.get_inputs()[0].name
    size=hop*(frames-1)
    step=size//2 if is_mask else size*3//4
    fade=min(int(RATE*0.8),size-step)
    out=np.zeros_like(x); weights=np.zeros(n,np.float32)
    starts=list(range(0,max(n-size,0)+1,step))
    if starts[-1]+size<n: starts.append(starts[-1]+step)
    print("MODEL",args.mode,"CPU",config.intra_op_num_threads,"threads",flush=True)
    for i,pos in enumerate(starts):
        end=min(n,pos+size); valid=end-pos
        block=x[:,pos:end]
        if valid<size: block=np.pad(block,((0,0),(0,size-valid)),mode="constant")
        spec=stft(block,nfft,hop)
        prediction=session.run(None,{input_name:planes(spec[:,:bins])})[0]
        if prediction.shape != (1,4,bins,frames): raise RuntimeError(f"Unexpected model shape {prediction.shape}")
        if not np.isfinite(prediction).all(): raise RuntimeError("Model produced invalid audio")
        estimate=complex_planes(prediction)
        if is_mask:
            estimate*=spec[:,:bins]
            estimate[:,0]=0
        else:
            estimate*=1.03
        full=np.zeros_like(spec); full[:,:bins]=estimate
        voice=istft(full,nfft,hop,size)[:,:valid]
        w=np.ones(valid,np.float32)
        f=min(fade,valid)
        if i>0: w[:f]*=np.linspace(0.001,1,f,dtype=np.float32)
        if i<len(starts)-1: w[-f:]*=np.linspace(1,0.001,f,dtype=np.float32)
        out[:,pos:end]+=voice*w; weights[pos:end]+=w
        print("PROGRESS",int((i+1)*95/len(starts)),flush=True)
    out/=np.maximum(weights,1e-8)
    instrumental=x-out
    if not np.isfinite(out).all(): raise RuntimeError("Non-finite audio after inference")
    peak=max(float(np.max(np.abs(out))),float(np.max(np.abs(instrumental))),1)
    gain=min(1.,0.999/peak) if peak>1 else 1.
    args.output.mkdir(parents=True,exist_ok=True)
    save_pcm24(args.output/"vocals.wav",out,gain)
    save_pcm24(args.output/"no_vocals.wav",instrumental,gain)
    print("PROGRESS 100",flush=True)
    print(f"BENCHMARK {args.mode}: audio={n/RATE:.2f}s elapsed={time.perf_counter()-start:.2f}s",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--mode",choices=SPECS,default="fast")
    p.add_argument("--models",type=Path)
    p.add_argument("--ffmpeg",type=Path)
    p.add_argument("--input",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--preview",action="store_true")
    args=p.parse_args()
    if args.self_test: self_test()
    else: separate(args)
