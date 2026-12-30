#!/usr/bin/env python3
"""History Epic Cinema Studio — 1–5 Minute Multi-Act 1080p Film Assembler & Mastering Engine.

Designed to scale seamlessly from 60-second viral historical highlights (8–10 shots)
up to 3–5 minute Douyin Mid-Video / 抖音精选 historical stories (25–45 shots):

  1. Hierarchical Chunked `xfade` Tree (`CHUNK_SIZE = 6`): Prevents FFmpeg filtergraph RAM spikes
     even on 40+ shot 5-minute films.
  2. Dual Narrative Soundstage:
     - Native character lip-sync dialogue + atmospheric foley preserved & actor-level normalized
     - Optional `build/narration_timing.json` hybrid documentary storyteller voiceover auto-mixed
       and auto-subtitled for 2.5–5 minute ancient folk-rule / mystery explainers.
  3. Adaptive Multi-Wave Film Score (`synth_epic_score`):
     - `< 110s` (Short Epic): 2-wave curve (`Brooding Dungeon/Court Tension -> Full War-Drum/Erhu/Choir Climax`)
     - `>= 110s` (2–5 min Feature): 5-wave curve (`Cold Suspense Intro -> Act 1 Conflict Swell ->
       Mid-Film Quiet Guqin Breathing Interlude -> Grand Final Climax Chorus -> Solemn Epitaph Coda`)
     - Speech-Window Sidechain Ducking (ducks strictly on spoken lines/narration, never fooled by wind/fire).
  4. 3-Piece Packaging:
     - Vertical Dynasty Identity Nameplates (竖排古籍人物名牌, e.g. 文天祥 [宋朝右丞相])
     - Centered punctuation-free cinema dialogue subtitles
     - Animated 1080p Black-Screen Blood-Crimson Brush-Calligraphy Epitaph End-Card (碑文尾卡)
     - Companion 1080x1440 (3:4) Golden/White Brush Calligraphy Homepage Cover + Multi-Panel QA Sheet.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfilt

SR = 48000
W, H = 1920, 1080
FPS = 30
LEAD_MELODY = 0.0  # 合成二胡和人声那一层：0 关，1 开（原版是 1；我们听着发塑料味，默认关）
CHUNK_SIZE = 6
SKILL_ROOT = Path(__file__).resolve().parent.parent


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr}")
    return proc


def load_font(candidates: list[str | Path], size: int) -> ImageFont.FreeTypeFont:
    for c in candidates:
        p = Path(c)
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    raise SystemExit("找不到能显示中文的字体，字幕会糊成一条。请装一款中文字体，或把路径加进 *_font_candidates()。")


def brush_font_candidates(work_dir: Path) -> list[str | Path]:
    return [
        work_dir / "assets" / "MaShanZheng-Regular.ttf",
        SKILL_ROOT / "assets" / "fonts" / "MaShanZheng-Regular.ttf",
        r"C:\Windows\Fonts\simkai.ttf",
        "/System/Library/Fonts/Supplemental/Kaiti.ttc",
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    ]


def serif_font_candidates() -> list[str | Path]:
    return [
        r"C:\Windows\Fonts\simsun.ttc",
        r"C:\Windows\Fonts\simkai.ttf",
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    ]


def sans_bold_candidates() -> list[str | Path]:
    return [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ]


def midi_to_hz(m: float | np.ndarray) -> float | np.ndarray:
    return 440.0 * (2.0 ** ((np.asarray(m) - 69.0) / 12.0))


def stereo_hall_reverb(left: np.ndarray, right: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    delays_ms = [(37.0, 41.0, 0.34), (73.0, 79.0, 0.27), (127.0, 137.0, 0.21), (211.0, 229.0, 0.16), (347.0, 367.0, 0.11)]
    sos_lp = butter(2, 2600.0, btype="low", fs=SR, output="sos")
    wet_l = np.zeros_like(left)
    wet_r = np.zeros_like(right)
    src_l = sosfilt(sos_lp, left)
    src_r = sosfilt(sos_lp, right)
    n = len(left)
    for dl_ms, dr_ms, g in delays_ms:
        dl = int(dl_ms * 0.001 * SR)
        dr = int(dr_ms * 0.001 * SR)
        if dl < n:
            wet_l[dl:] += g * (0.7 * src_l[: n - dl] + 0.3 * src_r[: n - dl])
        if dr < n:
            wet_r[dr:] += g * (0.7 * src_r[: n - dr] + 0.3 * src_l[: n - dr])
    return left * 0.78 + wet_l * 0.55, right * 0.78 + wet_r * 0.55


def build_multiwave_intensity(total_dur: float, climax_sec: float, n_samples: int) -> np.ndarray:
    """Build smooth musical arrangement intensity envelope [0..1].

    - For < 110s short films: 0.0 before `climax_sec`, rising smoothly to 1.0 from `climax_sec` to end.
    - For >= 110s long films (2–5 min): 5-wave dramatic arc:
        Wave 1 (0 -> 22%): Cold brooding tension (0.0)
        Wave 2 (22% -> 46%): First narrative swell (0.58)
        Wave 3 (46% -> climax_sec): Quiet mid-film guqin breathing valley (0.08) so ears never fatigue!
        Wave 4 (climax_sec -> end): Full war-drum + erhu + female choir apotheosis (1.0).
    """
    t = np.arange(n_samples, dtype=np.float64) / SR
    if total_dur < 110.0:
        return np.clip((t - climax_sec) / 1.1, 0.0, 1.0)

    c_sec = max(total_dur * 0.62, min(climax_sec, total_dur - 22.0))
    w1_end = total_dur * 0.22
    w2_end = min(total_dur * 0.46, c_sec - 12.0)

    env = np.zeros(n_samples, dtype=np.float64)
    if w2_end > w1_end + 4.0:
        up1 = np.clip((t - w1_end) / 2.2, 0.0, 1.0)
        dn1 = np.clip((t - w2_end) / 2.8, 0.0, 1.0)
        env += 0.58 * (up1 - dn1)
    env = np.maximum(env, np.clip((t - c_sec) / 1.4, 0.0, 1.0))
    return np.clip(env, 0.0, 1.0)


def synth_tragic_epic_score(total_dur: float, climax_sec: float) -> np.ndarray:
    """Synthesize uninterrupted Chinese historical cinema score (scales cleanly from 60s to 300s+)."""
    n = int(round(total_dur * SR)) + SR
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(1283)

    intensity = build_multiwave_intensity(total_dur, climax_sec, n)
    low_bed_weight = 1.0 - 0.55 * intensity

    # --- Layer A: Continuous Brooding Cello/Bass Drone + Guqin Plucks (active in tension & mid-film valleys) ---
    t_all = np.arange(n, dtype=np.float64) / SR
    bow_env = 0.55 + 0.25 * np.sin(2.0 * np.pi * 0.14 * t_all)
    drone_l = np.zeros(n)
    drone_r = np.zeros(n)
    for freq, amp, det in [(36.71, 0.32, 0.15), (73.42, 0.36, -0.22), (110.0, 0.20, 0.28), (146.83, 0.10, -0.35)]:
        ph_l = 2.0 * np.pi * freq * t_all
        ph_r = 2.0 * np.pi * (freq + det) * t_all + 0.7
        drone_l += amp * (np.sin(ph_l) + 0.35 * np.sin(2 * ph_l) + 0.14 * np.sin(3 * ph_l))
        drone_r += amp * (np.sin(ph_r) + 0.35 * np.sin(2 * ph_r) + 0.14 * np.sin(3 * ph_r))
    sos_cello = butter(2, 420.0, btype="low", fs=SR, output="sos")
    drone_l = sosfilt(sos_cello, drone_l) * bow_env * 0.24 * low_bed_weight
    drone_r = sosfilt(sos_cello, drone_r) * bow_env * 0.24 * low_bed_weight
    fi = min(int(1.8 * SR), n // 6)
    drone_l[:fi] *= np.linspace(0.0, 1.0, fi)
    drone_r[:fi] *= np.linspace(0.0, 1.0, fi)
    left += drone_l
    right += drone_r

    qin_notes = [50, 57, 53, 52, 50, 55, 57, 45]
    t_cur = 1.2
    idx = 0
    while t_cur < total_dur - 2.0:
        i0 = int(t_cur * SR)
        if i0 < n and intensity[i0] < 0.45:
            f0 = float(midi_to_hz(qin_notes[idx % len(qin_notes)]))
            nq = int(3.2 * SR)
            if i0 + nq < n:
                tq = np.arange(nq) / SR
                qsig = (
                    0.65 * np.sin(2 * np.pi * f0 * tq) * np.exp(-tq * 1.3)
                    + 0.28 * np.sin(2 * np.pi * f0 * 2.0 * tq) * np.exp(-tq * 2.4)
                    + 0.12 * np.sin(2 * np.pi * f0 * 3.0 * tq) * np.exp(-tq * 3.8)
                )
                att = min(int(0.025 * SR), nq // 4)
                qsig[:att] *= np.linspace(0.0, 1.0, att)
                pan = 0.38 if idx % 2 == 0 else 0.62
                w_q = float(1.0 - intensity[i0])
                left[i0 : i0 + nq] += qsig * 0.13 * w_q * (1.0 - pan + 0.3)
                right[i0 : i0 + nq] += qsig * 0.13 * w_q * (pan + 0.3)
        t_cur += 3.35 + rng.uniform(-0.15, 0.15)
        idx += 1

    t_hb = 2.5
    while t_hb < total_dur - 2.0:
        i0 = int(t_hb * SR)
        nhb = int(0.65 * SR)
        if i0 + nhb < n and intensity[i0] < 0.35:
            th = np.arange(nhb) / SR
            f_sweep = 62.0 * np.exp(-th * 6.5) + 34.0
            thump = np.sin(2 * np.pi * np.cumsum(f_sweep) / SR) * np.exp(-th * 6.0) * 0.16
            left[i0 : i0 + nhb] += thump
            right[i0 : i0 + nhb] += thump
        t_hb += 2.6

    # --- Layer B: Symphonic Strings + Ancient War-Drums + Erhu & Female Choir (scaled by `intensity`) ---
    beat_sec = 0.96
    bar_sec = 4.0 * beat_sec
    chords = [
        [38, 50, 57, 62, 65], [34, 46, 53, 58, 62], [31, 43, 50, 55, 58], [33, 45, 52, 57, 61],
        [38, 50, 57, 62, 65], [34, 46, 53, 58, 62], [29, 41, 48, 53, 57], [33, 45, 52, 57, 61],
        [31, 43, 50, 55, 58], [38, 50, 57, 62, 65], [34, 46, 53, 58, 62], [33, 45, 52, 57, 61],
        [38, 50, 57, 62, 65], [38, 50, 57, 62, 65],
    ]
    sos_str = butter(2, 1850.0, btype="low", fs=SR, output="sos")
    sos_imp = butter(2, 320.0, btype="low", fs=SR, output="sos")

    first_swell_idx = int(np.argmax(intensity > 0.05)) if np.any(intensity > 0.05) else int(climax_sec * SR)
    t_bar = first_swell_idx / SR
    bar_idx = 0
    while t_bar < total_dur + 0.5:
        i0 = int(t_bar * SR)
        if i0 >= n:
            break
        nb = min(int((bar_sec + 0.45) * SR), n - i0)
        bar_w = float(np.mean(intensity[i0 : i0 + nb]))
        if bar_w > 0.03:
            tb = np.arange(nb) / SR
            pad_l = np.zeros(nb)
            pad_r = np.zeros(nb)
            for v_i, m_note in enumerate(chords[bar_idx % len(chords)]):
                f = float(midi_to_hz(m_note))
                for det_hz, pan_l, pan_r in [(-0.35, 0.85, 0.35), (0.0, 0.65, 0.65), (0.38, 0.35, 0.85)]:
                    ph = 2 * np.pi * (f + det_hz) * tb + rng.uniform(0, 6.28)
                    sig = np.sin(ph) + 0.48 * np.sin(2 * ph) + 0.28 * np.sin(3 * ph) + 0.16 * np.sin(4 * ph) + 0.09 * np.sin(5 * ph)
                    amp_v = 0.26 if v_i == 0 else 0.16
                    pad_l += sig * amp_v * pan_l
                    pad_r += sig * amp_v * pan_r
            pad_l = sosfilt(sos_str, pad_l)
            pad_r = sosfilt(sos_str, pad_r)
            env = np.ones(nb)
            att = min(int(0.55 * SR), nb // 3)
            rel = min(int(0.65 * SR), nb // 3)
            if att > 1:
                env[:att] = np.linspace(0.0, 1.0, att)
            if rel > 1:
                env[-rel:] = np.linspace(1.0, 0.0, rel)
            w_slice = intensity[i0 : i0 + nb]
            left[i0 : i0 + nb] += pad_l * env * 0.22 * w_slice
            right[i0 : i0 + nb] += pad_r * env * 0.22 * w_slice

            for beat_off, d_amp in [(0.0, 0.36), (2.5 * beat_sec, 0.18), (3.5 * beat_sec, 0.22)]:
                id0 = int((t_bar + beat_off) * SR)
                nd = int(0.85 * SR)
                if id0 + nd < n and (t_bar + beat_off) < total_dur - 1.5 and intensity[id0] > 0.25:
                    td = np.arange(nd) / SR
                    f_sw = 92.0 * np.exp(-td * 9.0) + 41.0
                    body = np.sin(2 * np.pi * np.cumsum(f_sw) / SR) * np.exp(-td * 4.2)
                    imp = rng.normal(0, 1, nd) * np.exp(-td * 28.0) * 0.25
                    drum = (body + sosfilt(sos_imp, imp)) * d_amp * float(intensity[id0])
                    left[id0 : id0 + nd] += drum
                    right[id0 : id0 + nd] += drum

        t_bar += bar_sec
        bar_idx += 1

    melody = [
        (62, 2.0), (65, 1.0), (67, 1.0), (69, 2.5), (70, 0.5), (69, 1.0),
        (67, 2.0), (65, 1.0), (62, 1.0), (64, 1.5), (65, 0.5), (69, 2.0),
        (74, 2.5), (72, 0.5), (69, 1.0), (70, 2.0), (69, 1.0), (67, 1.0),
        (65, 2.0), (67, 1.0), (69, 1.0), (64, 3.0), (62, 1.0),
        (69, 2.0), (74, 2.0), (76, 1.5), (74, 0.5), (72, 1.0), (69, 1.0),
        (70, 2.0), (69, 1.0), (65, 1.0), (64, 2.0), (61, 2.0), (62, 4.0),
    ]
    mel_len = n - first_swell_idx
    if mel_len > SR:
        pitch_curve = np.full(mel_len, 62.0, dtype=np.float64)
        amp_curve = np.zeros(mel_len, dtype=np.float64)
        cur_s, idx_m = 0, 0
        while cur_s < mel_len:
            m_note, beats = melody[idx_m % len(melody)]
            seg_len = int(round(beats * beat_sec * SR))
            end_s = min(mel_len, cur_s + seg_len)
            actual = end_s - cur_s
            if actual <= 0:
                break
            pitch_curve[cur_s:end_s] = float(m_note)
            seg_env = np.ones(actual)
            if idx_m % 4 == 0:
                al = min(int(0.22 * SR), actual // 3)
                if al > 1:
                    seg_env[:al] = np.linspace(0.15, 1.0, al)
            if (idx_m + 1) % 4 == 0:
                rl = min(int(0.18 * SR), actual // 3)
                if rl > 1:
                    seg_env[-rl:] = np.linspace(1.0, 0.25, rl)
            amp_curve[cur_s:end_s] = seg_env
            cur_s = end_s
            idx_m += 1

        pitch_smooth = uniform_filter1d(pitch_curve, size=max(3, int(0.075 * SR)))
        tm = np.arange(mel_len) / SR
        vib = 0.15 * np.sin(2.0 * np.pi * 5.25 * tm) * (0.65 + 0.35 * np.sin(2.0 * np.pi * 0.35 * tm))
        freq_t = midi_to_hz(pitch_smooth + vib)
        phase = 2.0 * np.pi * np.cumsum(freq_t) / SR

        erhu_raw = 0.55 * np.sin(phase) + 0.45 * np.sin(2 * phase + 0.3) + 0.32 * np.sin(3 * phase + 0.7) + 0.20 * np.sin(4 * phase) + 0.12 * np.sin(5 * phase)
        erhu = (
            0.55 * sosfilt(butter(2, [550.0, 2500.0], btype="band", fs=SR, output="sos"), erhu_raw)
            + 0.45 * sosfilt(butter(2, 1600.0, btype="low", fs=SR, output="sos"), erhu_raw)
        ) * amp_curve

        ph_c1 = 2.0 * np.pi * np.cumsum(freq_t * 1.0015) / SR
        ph_c2 = 2.0 * np.pi * np.cumsum(freq_t * 1.998) / SR
        glot = np.sin(ph_c1) + 0.55 * np.sin(2 * ph_c1) + 0.35 * np.sin(3 * ph_c1) + 0.22 * np.sin(4 * ph_c1) + 0.28 * np.sin(ph_c2) + 0.14 * np.sin(2 * ph_c2)
        choir = (
            0.65 * sosfilt(butter(2, [620.0, 900.0], btype="band", fs=SR, output="sos"), glot)
            + 0.45 * sosfilt(butter(2, [1080.0, 1480.0], btype="band", fs=SR, output="sos"), glot)
        ) * amp_curve

        w_mel = LEAD_MELODY * intensity[first_swell_idx : first_swell_idx + mel_len] ** 1.15
        left[first_swell_idx : first_swell_idx + mel_len] += (erhu * 0.16 + choir * 0.20) * w_mel
        right[first_swell_idx : first_swell_idx + mel_len] += (erhu * 0.14 + choir * 0.22) * w_mel

    n_tot = int(round(total_dur * SR))
    left, right = stereo_hall_reverb(left[:n_tot], right[:n_tot])
    fo = min(int(1.6 * SR), n_tot // 5)
    if fo > 1:
        fc = np.linspace(1.0, 0.0, fo)
        left[-fo:] *= fc
        right[-fo:] *= fc

    score = np.stack([left, right], axis=1)
    return (score / float(np.max(np.abs(score)) + 1e-9)) * 0.72


def xfade_group(paths: list[Path], durs: list[float], xfades: list[float], out_mp4: Path) -> float:
    """Join up to CHUNK_SIZE segments in a single bounded FFmpeg filtergraph."""
    if len(paths) == 1:
        shutil.copyfile(paths[0], out_mp4)
        return durs[0]
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for p in paths:
        cmd.extend(["-i", str(p)])
    fc = []
    cur = "[0:v]"
    clen = durs[0]
    for i in range(1, len(paths)):
        xd = xfades[i - 1]
        nxt = f"[v{i}]"
        if xd <= 0.02:
            fc.append(f"{cur}[{i}:v]concat=n=2:v=1:a=0,settb=1/15360{nxt}")
            clen += durs[i]
        else:
            off = max(0.0, clen - xd)
            fc.append(f"{cur}[{i}:v]xfade=transition=fade:duration={xd:.4f}:offset={off:.4f}{nxt}")
            clen = clen + durs[i] - xd
        cur = nxt
    cmd.extend(["-filter_complex", ";".join(fc), "-map", cur, "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", str(out_mp4)])
    run_cmd(cmd)
    return clen


def hierarchical_xfade_tree(paths: list[Path], durs: list[float], xfades: list[float], td: Path, out_mp4: Path) -> None:
    """Recursively join arbitrary numbers of shots (10 to 50+) in chunks of CHUNK_SIZE."""
    level = 0
    cur_p = list(paths)
    cur_d = list(durs)
    cur_x = list(xfades)

    while len(cur_p) > CHUNK_SIZE:
        nxt_p: list[Path] = []
        nxt_d: list[float] = []
        nxt_x: list[float] = []
        i = 0
        c_idx = 0
        while i < len(cur_p):
            j = min(len(cur_p), i + CHUNK_SIZE)
            # Avoid leaving a tiny 1-clip orphan if we can split evenly
            if len(cur_p) - j == 1 and j - i > 2:
                j -= 1
            sub_p = cur_p[i:j]
            sub_d = cur_d[i:j]
            sub_x = cur_x[i : j - 1]
            chunk_out = td / f"xf_L{level}_{c_idx:02d}.mp4"
            cdur = xfade_group(sub_p, sub_d, sub_x, chunk_out)
            nxt_p.append(chunk_out)
            nxt_d.append(cdur)
            if j < len(cur_p):
                nxt_x.append(cur_x[j - 1])
            i = j
            c_idx += 1
        cur_p, cur_d, cur_x = nxt_p, nxt_d, nxt_x
        level += 1

    xfade_group(cur_p, cur_d, cur_x, out_mp4)


def render_epitaph_mp4(lines: list[str], dur_sec: float, work_dir: Path, out_mp4: Path) -> None:
    font_main = load_font([r"C:\Windows\Fonts\simkai.ttf", *brush_font_candidates(work_dir)], 46)
    font_hero = load_font(brush_font_candidates(work_dir), 60)

    n_frames = int(round(dur_sec * FPS))
    proc = subprocess.Popen([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
        str(out_mp4),
    ], stdin=subprocess.PIPE)
    assert proc.stdin is not None

    # 按行数上下居中，最后一行（大字）多隔一点
    top = (H - (len(lines) - 1) * 103 - 35 - 60) // 2
    y_positions = [top + i * 103 + (35 if i == len(lines) - 1 else 0) for i in range(len(lines))]
    for f_idx in range(n_frames):
        t = f_idx / FPS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dg = ImageDraw.Draw(glow)
        dt = ImageDraw.Draw(txt)

        for i, line in enumerate(lines):
            alpha = float(np.clip((t - (0.25 + i * 0.58)) / 0.65, 0.0, 1.0))
            if alpha <= 0.01:
                continue
            if t > dur_sec - 0.55:
                alpha *= float(np.clip((dur_sec - t) / 0.55, 0.0, 1.0))
            is_last = (i == len(lines) - 1)
            fnt = font_hero if is_last else font_main
            bbox = dt.textbbox((0, 0), line, font=fnt)
            x = (W - (bbox[2] - bbox[0])) // 2
            y = y_positions[i]
            ag, at = int(130 * alpha), int(255 * alpha)
            dg.text((x, y), line, font=fnt, fill=(140, 8, 8, ag), stroke_width=4, stroke_fill=(90, 0, 0, ag))
            dt.text((x, y), line, font=fnt, fill=(228, 28, 28, at) if is_last else (214, 34, 34, at), stroke_width=1, stroke_fill=(120, 10, 10, at))

        comp = Image.alpha_composite(Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(radius=6))), txt).convert("RGB")
        proc.stdin.write(cv2.cvtColor(np.array(comp), cv2.COLOR_RGB2BGR).tobytes())

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Epitaph render failed")


def make_nameplate_rgba(name: str, title: str, side: str = "left") -> np.ndarray:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    dc = ImageDraw.Draw(canvas)

    font_name = load_font(serif_font_candidates(), 48)
    font_role = load_font(serif_font_candidates(), 26)
    base_x = 140 if side == "left" else (W - 210)
    base_y = 240

    for idx, ch in enumerate(name):
        cy = base_y + idx * 58
        ds.text((base_x + 2, cy + 2), ch, font=font_name, fill=(0, 0, 0, 210), stroke_width=3, stroke_fill=(0, 0, 0, 210))
        dc.text((base_x, cy), ch, font=font_name, fill=(248, 248, 245, 245))

    rx, ry_top, step_r, bw = base_x + 62, base_y + 38, 32, 26
    for drw, col, off in [(ds, (0, 0, 0, 200), 2), (dc, (235, 235, 230, 230), 0)]:
        x0, y0 = rx + off, ry_top - 10 + off
        drw.line([(x0, y0 + 8), (x0, y0), (x0 + bw, y0), (x0 + bw, y0 + 8)], fill=col, width=2)
    for idx, ch in enumerate(title):
        cy = ry_top + 4 + idx * step_r
        ds.text((rx + 2, cy + 2), ch, font=font_role, fill=(0, 0, 0, 210), stroke_width=2, stroke_fill=(0, 0, 0, 210))
        dc.text((rx, cy), ch, font=font_role, fill=(238, 238, 234, 238))
    ry_bot = ry_top + 4 + len(title) * step_r + 6
    for drw, col, off in [(ds, (0, 0, 0, 200), 2), (dc, (235, 235, 230, 230), 0)]:
        x0, y0 = rx + off, ry_bot + off
        drw.line([(x0, y0 - 8), (x0, y0), (x0 + bw, y0), (x0 + bw, y0 - 8)], fill=col, width=2)

    return np.array(Image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(radius=3)), canvas))


def make_subtitle_rgba(text: str) -> np.ndarray:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    dc = ImageDraw.Draw(canvas)
    fnt = load_font(sans_bold_candidates(), 46)
    bbox = dc.textbbox((0, 0), text, font=fnt)
    x = (W - (bbox[2] - bbox[0])) // 2
    y = H - 122
    ds.text((x + 2, y + 3), text, font=fnt, fill=(0, 0, 0, 220), stroke_width=5, stroke_fill=(0, 0, 0, 220))
    dc.text((x, y), text, font=fnt, fill=(252, 252, 250, 255), stroke_width=2, stroke_fill=(15, 15, 15, 245))
    return np.array(Image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(radius=3.5)), canvas))


def alpha_blend_bgr(frame_bgr: np.ndarray, overlay_rgba: np.ndarray, weight: float) -> None:
    if weight <= 0.005:
        return
    ys, xs = np.where(overlay_rgba[:, :, 3] > 2)
    if len(ys) == 0:
        return
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
    sub = overlay_rgba[y0:y1, x0:x1]
    a = (sub[:, :, 3:4].astype(np.float32) / 255.0) * float(weight)
    dst = frame_bgr[y0:y1, x0:x1].astype(np.float32)
    frame_bgr[y0:y1, x0:x1] = np.clip(dst * (1.0 - a) + sub[:, :, 2::-1].astype(np.float32) * a, 0, 255).astype(np.uint8)


def generate_cover_3x4(hero_frame_bgr: np.ndarray, title: str, subtitle: str, work_dir: Path, out_jpg: Path) -> None:
    cw, ch = 1080, 1440
    fh, fw = hero_frame_bgr.shape[:2]
    scale = max(cw / fw, ch / fh)
    nw, nh = int(round(fw * scale)), int(round(fh * scale))
    resized = cv2.resize(hero_frame_bgr, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
    crop = resized[(nh - ch) // 2 : (nh - ch) // 2 + ch, (nw - cw) // 2 : (nw - cw) // 2 + cw]

    pil_bg = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)).convert("RGBA")
    g_arr = np.zeros((ch, cw, 4), dtype=np.uint8)
    ys = np.linspace(0.0, 1.0, ch)[:, None]
    g_arr[:, :, 3] = np.clip(np.clip((ys - 0.45) / 0.55, 0.0, 1.0) ** 1.35 * 215 + np.clip((0.22 - ys) / 0.22, 0.0, 1.0) * 95, 0, 230).astype(np.uint8)
    pil_bg = Image.alpha_composite(pil_bg, Image.fromarray(g_arr, mode="RGBA"))

    f_big = load_font(brush_font_candidates(work_dir), 200)
    f_sub = load_font(brush_font_candidates(work_dir), 132)
    txt_l = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sh_l = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ds, dt = ImageDraw.Draw(sh_l), ImageDraw.Draw(txt_l)

    b1 = dt.textbbox((0, 0), title, font=f_big)
    tx1, ty1 = (cw - (b1[2] - b1[0])) // 2, ch - 470
    ds.text((tx1 + 6, ty1 + 8), title, font=f_big, fill=(0, 0, 0, 240), stroke_width=14, stroke_fill=(0, 0, 0, 240))
    dt.text((tx1, ty1), title, font=f_big, fill=(255, 214, 68, 255), stroke_width=6, stroke_fill=(20, 12, 4, 255))

    b2 = dt.textbbox((0, 0), subtitle, font=f_sub)
    tx2, ty2 = (cw - (b2[2] - b2[0])) // 2, ch - 235
    ds.text((tx2 + 5, ty2 + 7), subtitle, font=f_sub, fill=(0, 0, 0, 240), stroke_width=12, stroke_fill=(0, 0, 0, 240))
    dt.text((tx2, ty2), subtitle, font=f_sub, fill=(252, 250, 245, 255), stroke_width=5, stroke_fill=(15, 15, 15, 255))

    final = Image.alpha_composite(Image.alpha_composite(pil_bg, sh_l.filter(ImageFilter.GaussianBlur(radius=8))), txt_l).convert("RGB")
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    final.save(str(out_jpg), quality=94)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("-o", "--output", type=Path, required=True)
    args = ap.parse_args()

    manifest_path = args.manifest.resolve()
    work_dir = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    videos: list[dict[str, Any]] = manifest["videos"]
    epitaph_cfg: dict[str, Any] | None = manifest.get("epitaph")

    nar_index_path = work_dir / "build" / "narration_timing.json"
    nar_records: dict[str, Any] = (
        json.loads(nar_index_path.read_text(encoding="utf-8")) if nar_index_path.exists() else {}
    )

    with tempfile.TemporaryDirectory() as td_str:
        td = Path(td_str)
        seg_mp4s: list[Path] = []
        seg_wavs: list[Path] = []
        seg_durs: list[float] = []
        xfades: list[float] = []

        for idx, v in enumerate(videos):
            src = (work_dir / v["output"]).resolve()
            t0 = float(v.get("trim_start", 0.0))
            t1 = float(v.get("trim_end", 8.0))
            dur = round(t1 - t0, 4)
            seg_v = td / f"seg_{idx:02d}.mp4"
            seg_a = td / f"seg_{idx:02d}.wav"

            vf = (
                f"trim=start={t0:.4f}:end={t1:.4f},setpts=PTS-STARTPTS,"
                f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.42:3:3:0.0,fps={FPS},format=yuv420p"
            )
            run_cmd(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", str(seg_v)])
            run_cmd(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", str(src), "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", str(seg_a)])
            seg_mp4s.append(seg_v)
            seg_wavs.append(seg_a)
            seg_durs.append(dur)
            xfades.append(float(v.get("xfade_after", 0.25)))

        if epitaph_cfg and epitaph_cfg.get("lines"):
            ep_dur = float(epitaph_cfg.get("duration_sec", 6.2))
            ep_mp4 = td / "seg_epitaph.mp4"
            render_epitaph_mp4(epitaph_cfg["lines"], ep_dur, work_dir, ep_mp4)
            seg_mp4s.append(ep_mp4)
            seg_durs.append(ep_dur)
        else:
            xfades = xfades[:-1]

        t_starts: list[float] = [0.0]
        for i in range(1, len(seg_mp4s)):
            t_starts.append(t_starts[i - 1] + seg_durs[i - 1] - xfades[i - 1])
        total_dur = t_starts[-1] + seg_durs[-1]
        print(f"[Timeline] {len(videos)} shots | Total runtime = {total_dur:.2f}s")

        joined_raw = td / "joined_raw.mp4"
        hierarchical_xfade_tree(seg_mp4s, seg_durs, xfades, td, joined_raw)

        overlay_events: list[tuple[float, float, float, np.ndarray]] = []
        speech_windows: list[tuple[float, float]] = []
        climax_id = manifest.get("meta", {}).get("climax_clip_id", "CLIP_04")
        climax_off = float(manifest.get("meta", {}).get("climax_offset_in_clip_sec", 4.8))
        climax_global_sec = total_dur * 0.40
        hero_cover_time = total_dur * 0.35

        for idx, v in enumerate(videos):
            g0 = t_starts[idx]
            cid = v["id"]
            if cid == climax_id:
                climax_global_sec = g0 + climax_off
                hero_cover_time = g0 + min(seg_durs[idx] - 0.5, climax_off + 1.0)

            np_cfg = v.get("nameplate")
            if np_cfg:
                overlay_events.append((g0 + float(np_cfg["start"]), g0 + float(np_cfg["end"]), 0.35, make_nameplate_rgba(np_cfg["name"], np_cfg["title"], np_cfg.get("side", "left"))))

            for sub in v.get("subs", []):
                gs, ge = g0 + float(sub["start"]), g0 + float(sub["end"])
                overlay_events.append((gs, ge, 0.10, make_subtitle_rgba(sub["text"])))
                speech_windows.append((max(0.0, gs - 0.25), min(total_dur, ge + 0.30)))

            # Auto-subtitle hybrid narrator lines if no explicit `subs` were provided
            if cid in nar_records and not v.get("subs"):
                nrec = nar_records[cid]
                gs = g0 + float(nrec["offset_sec"])
                ge = min(g0 + seg_durs[idx] - 0.15, gs + float(nrec["duration_sec"]))
                overlay_events.append((gs, ge, 0.10, make_subtitle_rgba(nrec["text"])))
                speech_windows.append((max(0.0, gs - 0.20), min(total_dur, ge + 0.25)))

        titled_mp4 = td / "titled_video.mp4"
        cap = cv2.VideoCapture(str(joined_raw))
        enc = subprocess.Popen([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
            "-i", "-", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
            str(titled_mp4),
        ], stdin=subprocess.PIPE)
        assert enc.stdin is not None

        hero_bgr: np.ndarray | None = None
        hero_f = int(round(hero_cover_time * FPS))
        f_i = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if f_i == hero_f or hero_bgr is None:
                hero_bgr = frame.copy()
            t_cur = f_i / FPS
            for gs, ge, fd, rgba in overlay_events:
                if gs <= t_cur <= ge:
                    alpha_blend_bgr(frame, rgba, min(1.0, (t_cur - gs) / max(0.02, fd), (ge - t_cur) / max(0.02, fd)))
            enc.stdin.write(frame.tobytes())
            f_i += 1
        cap.release()
        enc.stdin.close()
        if enc.wait() != 0:
            raise RuntimeError("Overlay burn failed")

        # Audio mix: native dialogue/foley + optional hybrid narrator VO + multi-wave score
        n_samples = int(round(total_dur * SR))
        dialog_bus = np.zeros((n_samples, 2), dtype=np.float64)

        for idx, wav_p in enumerate(seg_wavs):
            _, raw = wavfile.read(str(wav_p))
            arr = raw.astype(np.float64) / 32767.0
            if arr.ndim == 1:
                arr = np.stack([arr, arr], axis=1)
            is_dlg = bool(videos[idx].get("is_dialogue", False))
            rms = float(np.sqrt(np.mean(arr ** 2) + 1e-12))
            if is_dlg and rms > 1e-4:
                arr = np.clip(arr * np.clip(0.145 / rms, 0.55, 2.6), -0.92, 0.92)
            else:
                arr = arr * np.clip(0.048 / max(rms, 1e-4), 0.35, 1.35)

            fn = min(int(0.14 * SR), len(arr) // 4)
            if fn > 1:
                r = np.linspace(0.0, 1.0, fn)[:, None]
                arr[:fn] *= r
                arr[-fn:] *= r[::-1]
            i0 = int(round(t_starts[idx] * SR))
            nc = min(len(arr), n_samples - i0)
            if nc > 0 and i0 >= 0:
                dialog_bus[i0 : i0 + nc] += arr[:nc]

            cid = videos[idx]["id"]
            if cid in nar_records:
                nrec = nar_records[cid]
                nwav = work_dir / nrec["wav"]
                if nwav.exists():
                    _, ndata = wavfile.read(str(nwav))
                    nsig = ndata.astype(np.float64) / 32767.0
                    nst = np.stack([nsig, nsig], axis=1)
                    ni0 = int(round((t_starts[idx] + float(nrec["offset_sec"])) * SR))
                    nnc = min(len(nst), n_samples - ni0)
                    if nnc > 0 and ni0 >= 0:
                        dialog_bus[ni0 : ni0 + nnc] += nst[:nnc]

        score_bus = synth_tragic_epic_score(total_dur, climax_global_sec)[:n_samples]
        speech_mask = np.zeros(n_samples, dtype=np.float64)
        for ws, we in speech_windows:
            is0, ie0 = max(0, int(round(ws * SR))), min(n_samples, int(round(we * SR)))
            if ie0 > is0:
                speech_mask[is0:ie0] = 1.0
        speech_smooth = uniform_filter1d(speech_mask, size=int(0.38 * SR))

        wave_env = build_multiwave_intensity(total_dur, climax_global_sec, n_samples)
        idle_curve = 0.52 * (1.0 - wave_env) + 0.88 * wave_env
        duck_curve = 0.24 * (1.0 - wave_env) + 0.32 * wave_env
        music_gain = idle_curve * (1.0 - speech_smooth) + duck_curve * speech_smooth

        master_mix = dialog_bus + score_bus * music_gain[:, None]
        pk = float(np.max(np.abs(master_mix)) + 1e-9)
        if pk > 0.94:
            master_mix *= 0.94 / pk

        raw_mix_wav = td / "raw_mix.wav"
        wavfile.write(str(raw_mix_wav), SR, (master_mix * 32767.0).astype(np.int16))

        out_mp4 = args.output.resolve()
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        run_cmd([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(titled_mp4), "-i", str(raw_mix_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p", "-color_range", "tv",
            "-af", "loudnorm=I=-14.0:TP=-1.2:LRA=9.0",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
            "-movflags", "+faststart",
            str(out_mp4),
        ])

        cover_jpg = out_mp4.parent / "cover_3x4.jpg"
        if hero_bgr is not None:
            meta = manifest.get("meta", {})
            generate_cover_3x4(hero_bgr, meta.get("cover_title", "历史剧"), meta.get("cover_subtitle", "风云录"), work_dir, cover_jpg)

        qa_jpg = out_mp4.parent / "qa_contact_sheet.jpg"
        cols, rows = (5, 4) if len(videos) >= 16 else (4, 3)
        step_s = max(1.0, total_dur / (cols * rows + 0.2))
        run_cmd([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(out_mp4), "-vf", f"fps=1/{step_s:.3f},scale=420:-1,tile={cols}x{rows}",
            "-frames:v", "1", str(qa_jpg),
        ])
        print(f"[Done] 1080p Film -> {out_mp4}")
        print(f"[Done] 3:4 Cover  -> {cover_jpg}")
        print(f"[Done] QA Sheet   -> {qa_jpg}")


if __name__ == "__main__":
    main()
