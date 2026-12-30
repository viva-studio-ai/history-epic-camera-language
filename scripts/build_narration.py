#!/usr/bin/env python3
"""History Epic Cinema Studio — Stage 1 Optional Narrator Voiceover Builder (for 2.5–5 min Hybrid Films).

For `pure_dialogue` films (e.g. 1–2.5 min historical battle/martyrdom scenes), 0 narrator lines are needed
and this script exits cleanly with an empty `build/narration_timing.json`.

For `hybrid_story` long-form films (2.5–5 min ancient social-rule / historical mystery explainers),
this script synthesizes deep documentary male narration (`zh-CN-YunjianNeural` via free `edge-tts`,
or imports external human/CosyVoice/MiniMax audio from `--narration-dir`) for shots carrying `"narration"`,
trims leading/trailing silence, normalizes level, and writes `build/narration_timing.json`.

Usage:
  python scripts/build_narration.py project_manifest.json
  python scripts/build_narration.py project_manifest.json --narration-dir audio/custom_vo
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from scipy.io import wavfile

SR = 48000


def trim_silence(samples: np.ndarray, thresh_db: float = -38.0, pad_ms: float = 40.0) -> np.ndarray:
    fl = int(SR * 0.01)
    nf = len(samples) // fl
    if nf < 2:
        return samples
    rms = np.sqrt(np.mean(samples[: nf * fl].reshape(nf, fl) ** 2, axis=1) + 1e-12)
    act = np.where(rms > 10.0 ** (thresh_db / 20.0))[0]
    if len(act) == 0:
        return samples
    pad = int(SR * pad_ms / 1000.0)
    out = samples[max(0, act[0] * fl - pad) : min(len(samples), (act[-1] + 1) * fl + pad)].copy()
    fd = min(int(SR * 0.01), len(out) // 4)
    if fd > 1:
        r = np.linspace(0.0, 1.0, fd)
        out[:fd] *= r
        out[-fd:] *= r[::-1]
    return out


def decode_mono(src: Path, tmp_dir: Path, stem: str) -> np.ndarray:
    wav = tmp_dir / f"{stem}_mono.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(wav)],
        check=True,
    )
    _, d = wavfile.read(str(wav))
    sig = trim_silence(d.astype(np.float64) / 32767.0)
    rms = float(np.sqrt(np.mean(sig ** 2) + 1e-12))
    if rms > 1e-5:
        sig = np.clip(sig * (0.155 / rms), -0.92, 0.92)
    return sig


async def synth_one(text: str, voice: str, rate: str, pitch: str, tmp_dir: Path, stem: str) -> np.ndarray:
    import edge_tts

    clean = text.strip()
    if not clean.endswith(("。", "？", "！", ".", "?", "!")):
        clean += "。"
    mp3 = tmp_dir / f"{stem}.mp3"
    last_err: Exception | None = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(clean, voice=voice, rate=rate, pitch=pitch)
            await comm.save(str(mp3))
            if mp3.exists() and mp3.stat().st_size > 200:
                return decode_mono(mp3, tmp_dir, stem)
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed on {stem}: {last_err}")


async def run_all(manifest_path: Path, ext_dir: Path | None) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    work_dir = manifest_path.parent
    build_dir = work_dir / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    audio_cfg = manifest.get("audio", {})
    voice = audio_cfg.get("narrator_voice", "zh-CN-YunjianNeural")
    rate = audio_cfg.get("narration_rate", "-4%")
    pitch = audio_cfg.get("narration_pitch", "-3Hz")

    records: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as td_s:
        td = Path(td_s)
        for v in manifest.get("videos", []):
            nar = v.get("narration")
            if not nar:
                continue
            cid = v["id"]
            text = nar["text"] if isinstance(nar, dict) else str(nar)
            offset = float(nar.get("offset_sec", 0.35)) if isinstance(nar, dict) else 0.35

            ext_file: Path | None = None
            if ext_dir and ext_dir.exists():
                for ext in (".wav", ".mp3", ".m4a", ".flac"):
                    cand = ext_dir / f"{cid}{ext}"
                    if cand.exists():
                        ext_file = cand
                        break

            if ext_file:
                sig = decode_mono(ext_file, td, cid)
            else:
                sig = await synth_one(text, voice, rate, pitch, td, cid)

            out_wav = build_dir / f"nar_{cid}.wav"
            wavfile.write(str(out_wav), SR, (sig * 32767.0).astype(np.int16))
            dur = round(len(sig) / SR, 3)
            records[cid] = {
                "wav": f"build/nar_{cid}.wav",
                "text": text.strip().rstrip("。？！"),
                "offset_sec": offset,
                "duration_sec": dur,
            }
            print(f"[Narration] {cid}: {dur:.2f}s -> {out_wav.name}")

    out_json = build_dir / "narration_timing.json"
    out_json.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Done] {len(records)} narration track(s) indexed -> {out_json}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--narration-dir", type=Path, default=None)
    args = ap.parse_args()
    asyncio.run(run_all(args.manifest.resolve(), args.narration_dir))


if __name__ == "__main__":
    main()
