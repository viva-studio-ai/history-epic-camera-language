#!/usr/bin/env python3
"""按 cut.json 剪片：画面和声音分开排。照 templates/cut.suwu_62s.json 改最省事。

每个镜头一行，时间都是「源片里的秒数」：
  clip      源片路径（相对 cut.json）
  in / out  画面用哪一段
  lead      声音比画面早到几秒（负数 = 晚到），默认 0.1
  tail      画面切走以后，声音再留几秒，默认 0.1；源片不够长时会提醒
  fade      声音淡入淡出各几秒，默认 0.2
  zoom      [开头倍数, 结尾倍数]，1 = 原样；focus [x, y] 放大时对准哪里（0-1）
  dialogue  true = 有台词，按人声响度处理
  subs      [[起, 止, 字], ...]，可加第 4 个数，把字幕往下挪几个像素
  nameplate [名字, 身份, 出现, 消失]，后两个从镜头开头算
  caption   [出现, 消失, 第一行, 第二行...] 画面左侧的时间地点小字，从镜头开头算
  speed     1 = 原速，0.8 = 放慢，环境声会一起放慢；有台词的镜头不要动
  mute      true = 不要这条的声音
  saturation 1 = 原样；镜头颜色和前后不搭时往下调

整部片子的设置，和 shots 并排写：
  climax    [第几个镜头, 源片第几秒]，镜头从 1 数起，配乐在这里起来；秒数写 null = 镜头开头
  score     false = 不要合成配乐，默认要
  epitaph   {"duration_sec": 6, "lines": [...]} 片尾字，最后一行最大。和前一个镜头叠化 0.8 秒，
            所以总长 = 镜头加起来 - 0.8 + 片尾字的秒数

用法：python3 scripts/cut_film.py cut.json -o output/film.mp4
"""
import argparse, json, math, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble_history_epic as A
FPS, W, H, SR = A.FPS, A.W, A.H, A.SR


def probe(p):
    if not Path(p).is_file(): sys.exit(f'找不到源片：{p}')
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)], capture_output=True, text=True)
    return float(r.stdout)


def has_audio(p):
    return bool(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', str(p)], capture_output=True, text=True).stdout.strip())


def frames_of(p, a, b):
    """只读需要的那一段，返回 (帧列表, 源帧率, 第一帧的时间)。"""
    c = cv2.VideoCapture(str(p)); fps = c.get(cv2.CAP_PROP_FPS); i0, i1 = int(a * fps), int(b * fps) + 2; out = []; i = 0
    while i <= i1:
        ok, f = c.read()
        if not ok: break
        if i >= i0: out.append(f)
        i += 1
    return out, fps, i0 / fps


def dur_of(s):
    return round((s['out'] - s['in']) / s.get('speed', 1) * FPS) / FPS


def make_caption(lines):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); f = A.load_font(A.serif_font_candidates(), 58); y = int(H * .3)
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d1, d2 = ImageDraw.Draw(sh), ImageDraw.Draw(im)
    for t in lines:
        d1.text((150, y), t, font=f, fill=(0, 0, 0, 255), stroke_width=5, stroke_fill=(0, 0, 0, 255)); d2.text((150, y), t, font=f, fill=(248, 244, 234, 255)); y += 84
    return np.array(Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)), im))


def black_bars(f):
    """上下黑边各占多少（0-1）。模型有时会自带电影黑边，混进来会一跳一跳。"""
    row = f.max(axis=(1, 2)); h = len(row); ok = np.where(row > 24)[0]
    return (0, 0) if len(ok) == 0 else (ok[0] / h, 1 - (ok[-1] + 1) / h)


def render_shot(i, s, root, td):
    n = round(dur_of(s) * FPS); fr, sf, t0 = frames_of(root / s['clip'], s['in'], s['out'])
    if not fr: raise SystemExit(f"第 {i+1} 镜读不到画面：{s['clip']}")
    z = s.get('zoom', [1, 1]); cx, cy = s.get('focus', [.5, .5]); sat = s.get('saturation', 1); q = td / f'{i:03d}.mp4'
    top, bot = black_bars(fr[len(fr) // 2])
    need = math.ceil(100 / (1 - 2 * max(top, bot)) + 1) / 100 if min(top, bot) > .01 else 1
    if min(z) < need: print(f"  注意：第 {i+1} 镜上下有黑边，zoom 的两个数都写到 {need:.2f} 以上，focus 的第二个数用 0.5")
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'unsharp=5:5:0.42:3:3:0', '-c:v', 'libx264', '-preset', 'fast', '-crf', '16', '-pix_fmt', 'yuv420p', str(q)], stdin=subprocess.PIPE)
    for k in range(n):
        x = fr[min(len(fr) - 1, max(0, round((s['in'] - t0 + k / FPS * s.get('speed', 1)) * sf)))]; h, w = x.shape[:2]
        g = z[0] + (z[1] - z[0]) * k / max(1, n - 1); cw, ch = w / g, h / g; ox, oy = (w - cw) * cx, (h - ch) * cy
        y = cv2.warpAffine(x, np.array([[W / cw, 0, -ox * W / cw], [0, H / ch, -oy * H / ch]], np.float64), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        if sat != 1: y = cv2.addWeighted(y, sat, cv2.cvtColor(cv2.cvtColor(y, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR), 1 - sat, 0)
        p.stdin.write(y.tobytes())
    p.stdin.close()
    if p.wait(): raise SystemExit(f'第 {i+1} 镜转码失败')
    return q


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cut', type=Path); ap.add_argument('-o', '--output', type=Path, required=True); a = ap.parse_args()
    root = a.cut.resolve().parent; c = json.loads(a.cut.read_text('utf-8')); shots = c['shots']; out = a.output.resolve(); out.parent.mkdir(parents=True, exist_ok=True)
    T, t = [], 0.0
    for i, s in enumerate(shots):
        d = probe(root / s['clip'])
        if not 0 <= s['in'] < s['out'] <= d + .05: raise SystemExit(f"第 {i+1} 镜的 in/out 超出源片（{d:.2f} 秒）")
        T.append(t); t += dur_of(s)
    body, ep = t, c.get('epitaph'); XF, EP = (.8, float(ep.get('duration_sec', 6))) if ep else (0, 0); total = body - XF + EP
    print(f'{len(shots)} 个镜头，画面 {body:.1f} 秒，总长 {total:.1f} 秒')
    for x, s in zip(T, shots): print(f"  {x:6.2f}  {s.get('name', s['clip'])}")
    subs, plates, caps = [], [], []
    for x, s in zip(T, shots):
        for z in s.get('subs', []): subs.append((x + z[0] - s['in'], x + z[1] - s['in'], z[2], z[3] if len(z) > 3 else 0))
        if s.get('caption'): z = s['caption']; caps.append((x + z[0], x + z[1], z[2:]))
        if s.get('nameplate'): n = s['nameplate']; plates.append((x + n[2], x + n[3], n[0], n[1]))
    ci, ct = c.get('climax', [len(shots) * 2 // 3, None]); climax = T[ci - 1] + ((ct - shots[ci - 1]['in']) if ct is not None else 0)
    with tempfile.TemporaryDirectory() as d:
        td = Path(d)
        with ThreadPoolExecutor(3) as ex: qs = list(ex.map(lambda z: render_shot(z[0], z[1], root, td), enumerate(shots)))
        (td / 'l.txt').write_text(''.join(f"file '{q}'\n" for q in qs)); A.run_cmd(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(td / 'l.txt'), '-c', 'copy', str(td / 'b.mp4')])
        if ep: A.render_epitaph_mp4(ep['lines'], EP, root, td / 'e.mp4')
        n = round(total * SR); bus = np.zeros((n, 2))
        for i, (x, s) in enumerate(zip(T, shots)):
            if s.get('mute'): continue
            v = s.get('speed', 1); full = probe(root / s['clip']); a0, a1 = max(0, s['in'] - s.get('lead', .1)), min(full, s['out'] + s.get('tail', .1)); w = td / f'a{i}.wav'
            if s.get('tail', 0) and s['out'] + s['tail'] > full + .05: print(f"  注意：第 {i+1} 镜 tail 写了 {s['tail']} 秒，源片只够 {max(0, full - s['out']):.1f} 秒")
            tempo = [] if v == 1 else ['-af', ','.join(['atempo=0.5'] * int(max(0, math.floor(math.log(v, .5)))) + [f"atempo={v / .5 ** max(0, math.floor(math.log(v, .5))):.4f}"])]
            if not has_audio(root / s['clip']): sys.exit(f"第 {i+1} 镜的源片没有声音：{s['clip']}。在剪辑表里给这一镜加上 \"mute\": true")
            A.run_cmd(['ffmpeg', '-y', '-v', 'error', '-ss', f'{a0:.3f}', '-t', f'{a1-a0:.3f}', '-i', str(root / s['clip']), *tempo, '-ac', '2', '-ar', str(SR), str(w)])
            y = wavfile.read(w)[1].astype(float) / 32767; r = np.sqrt(np.mean(y ** 2) + 1e-12)
            y = np.clip(y * np.clip(.145 / r, .55, 2.6), -.92, .92) if s.get('dialogue') else y * np.clip(.04 / max(r, 1e-4), .35, 2.2)
            f = min(int(s.get('fade', .2) * SR), len(y) // 3)
            if f > 0: y[:f] *= np.linspace(0, 1, f)[:, None]; y[-f:] *= np.linspace(1, 0, f)[:, None]
            p0 = round((x + (a0 - s['in']) / v) * SR)
            if p0 < 0: y = y[-p0:]; p0 = 0
            k = min(len(y), n - p0); bus[p0:p0 + k] += y[:k]
        if c.get('score', True):
            mask = np.zeros(n)
            for p, q, *_ in subs: mask[max(0, int((p - .25) * SR)):int((q + .3) * SR)] = 1
            sm = uniform_filter1d(mask, int(.38 * SR)); w = A.build_multiwave_intensity(total, climax, n)
            bus += A.synth_tragic_epic_score(total, climax)[:n] * ((.52 * (1 - w) + .88 * w) * (1 - sm) + (.24 * (1 - w) + .32 * w) * sm)[:, None]
        bus *= min(1, .94 / (np.abs(bus).max() + 1e-9)); wavfile.write(td / 'm.wav', SR, (bus * 32767).astype(np.int16))
        ov = [(p, q, .1, np.roll(A.make_subtitle_rgba(x), dy, axis=0)) for p, q, x, dy in subs] + [(p, q, .3, A.make_nameplate_rgba(x, y, 'left')) for p, q, x, y in plates] + [(p, q, .4, make_caption(z)) for p, q, z in caps]
        c1 = cv2.VideoCapture(str(td / 'b.mp4')); c2 = cv2.VideoCapture(str(td / 'e.mp4')) if ep else None; nb, nx = round(body * FPS), round(XF * FPS); last = card = None
        p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', str(td / 'm.wav'), '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-af', 'loudnorm=I=-14:TP=-1.2:LRA=9', '-c:a', 'aac', '-b:a', '192k', '-ar', str(SR), '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
        for k in range(round(total * FPS)):
            if k < nb:
                ok, x = c1.read(); x = x if ok else last; last = x.copy()
            if ep and k >= nb - nx:
                ok, y = c2.read(); y = y if ok else card; card = y; x = y if k >= nb else cv2.addWeighted(x, 1 - (k - nb + nx) / nx, y, (k - nb + nx) / nx, 0)
            for p0, p1, fd, im in ov:
                if p0 <= k / FPS <= p1: A.alpha_blend_bgr(x, im, min(1, (k / FPS - p0) / fd, (p1 - k / FPS) / fd))
            p.stdin.write(x.tobytes())
        p.stdin.close()
        if p.wait(): raise SystemExit('合成失败')
    print('完成：', out)


if __name__ == '__main__': main()
