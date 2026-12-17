"""Offline Demucs worker: use bundled FFmpeg for WAV output without TorchAudio backends."""
import multiprocessing
import os
import subprocess
import sys
import tempfile
from pathlib import Path
import wave

def install_wav_writer():
    import torchaudio
    original_save = torchaudio.save
    import numpy as np

    def save(uri, src, sample_rate, channels_first=True, format=None,
             encoding=None, bits_per_sample=None, buffer_size=4096,
             backend=None, compression=None):
        # Demucs exports WAV stems. Avoid TorchAudio's optional native backends.
        if (format or Path(uri).suffix.lstrip(".")).lower() != "wav":
            return original_save(uri, src, sample_rate, channels_first=channels_first,
                                 format=format, encoding=encoding,
                                 bits_per_sample=bits_per_sample, buffer_size=buffer_size,
                                 backend=backend, compression=compression)
        samples = src.detach().cpu().float().numpy()
        if samples.ndim != 2:
            raise ValueError("Expected a 2-dimensional audio tensor")
        if channels_first:
            samples = samples.T
        if not np.isfinite(samples).all():
            raise ValueError("Audio contains non-finite samples")
        bits = bits_per_sample or (32 if encoding == "PCM_F" else 16)
        target = Path(uri)
        if encoding in (None, "PCM_S") and bits in (16, 24, 32):
            # Standard-library PCM WAV writer: no extra runtime or DLL required.
            with wave.open(str(target), "wb") as out:
                out.setnchannels(samples.shape[1])
                out.setsampwidth(bits // 8)
                out.setframerate(sample_rate)
                scale = 2 ** (bits - 1)
                for start in range(0, len(samples), 65536):
                    block = samples[start:start + 65536].astype(np.float64)
                    pcm = np.clip(np.rint(block * scale), -scale, scale - 1)
                    if bits == 16:
                        data = pcm.astype("<i2").tobytes()
                    elif bits == 32:
                        data = pcm.astype("<i4").tobytes()
                    else:
                        values = np.ascontiguousarray(pcm, dtype="<i4").view(np.uint8).reshape(-1, 4)
                        data = values[:, :3].tobytes()
                    out.writeframesraw(data)
            return
        if encoding == "PCM_F" and bits == 32:
            # Existing bundled FFmpeg handles optional float WAV output.
            if getattr(sys, "frozen", False):
                ffmpeg = Path(sys.executable).resolve().parent.parent / "bin" / "ffmpeg.exe"
            else:
                import shutil
                ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                raise RuntimeError("FFmpeg unavailable for float WAV")
            subprocess.run([str(ffmpeg), "-v", "error", "-y", "-f", "f32le",
                            "-ar", str(sample_rate), "-ac", str(samples.shape[1]),
                            "-i", "pipe:0", "-c:a", "pcm_f32le", str(target)],
                           input=samples.astype("<f4").tobytes(), check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return
        raise ValueError(f"Unsupported WAV encoding: {encoding}, {bits} bits")

    torchaudio.save = save

def wav_self_test():
    import torch
    import torchaudio
    import struct
    signal = torch.tensor([[0.5, -0.5, 0.0], [-0.25, 0.25, 0.0]])
    with tempfile.TemporaryDirectory() as temp:
        for bits in (16, 24, 32):
            p = Path(temp) / f"test-{bits}.wav"
            torchaudio.save(str(p), signal, 44100, encoding="PCM_S", bits_per_sample=bits)
            with wave.open(str(p), "rb") as r:
                assert (r.getnchannels(), r.getsampwidth(), r.getframerate(), r.getnframes()) == (2, bits // 8, 44100, 3)
                data = r.readframes(3)
                decoded = [int.from_bytes(data[i:i+bits//8], "little", signed=True)
                           for i in range(0, len(data), bits//8)]
                scale = 2 ** (bits - 1)
                assert decoded == [int(v * scale) for v in (0.5, -0.25, -0.5, 0.25, 0, 0)]
    print("PCM WAV export self-test passed (16/24/32-bit stereo).", flush=True)

def main():
    multiprocessing.freeze_support()
    if "--wav-self-test" in sys.argv:
        install_wav_writer()
        wav_self_test()
        return
    if "--repo" not in sys.argv:
        raise SystemExit("Yerel model klasoru gerekli; agdan model indirme kapali.")
    i = sys.argv.index("--repo")
    if i + 1 >= len(sys.argv) or not Path(sys.argv[i + 1]).is_dir():
        raise SystemExit("Yerel AI modelleri bulunamadi.")
    install_wav_writer()
    from demucs.separate import main as separate
    separate()

if __name__ == "__main__":
    main()
