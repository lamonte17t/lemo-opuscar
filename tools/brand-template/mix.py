"""Musik sintesis asli pada BPM brand + SFX + narasi -> out/mix.wav. Musik turun 15 dB saat ada narasi. TANPA_MUSIK=1: versi tanpa musik.
Titik awal: sesuaikan instrumen dengan 'Prompt musik' dan 'SFX' di MOTION.md dan palet suara STYLE.md."""
import json, os, subprocess, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(Path(os.environ['LIB']) / 'core' / 'audio'))
import sfx, soundfile as sf
SR = sfx.SR
B = json.load(open(HERE / 'brand.json', encoding='utf-8')); T = json.load(open(HERE / 'out/timeline.json', encoding='utf-8'))
dur, beat = T['dur'], T['beat']; N = int(dur * SR); mus, fx, vo = (np.zeros((N, 2)) for _ in range(3))
hz = lambda m: 440 * 2 ** ((m - 69) / 12)

def tone(m, d, tau, harm):
    t = sfx.t_(d); y = sum(a * np.sin(2 * np.pi * hz(m) * k * t) for k, a in enumerate(harm, 1))
    return y * np.exp(-t / tau) * np.minimum(1, t / .006) * np.minimum(1, (d - t) / .02)

def kick():
    t = sfx.t_(.28); return np.sin(2 * np.pi * (48 * t + 5.5 * (1 - np.exp(-t / .03)))) * np.exp(-t / .09)

cepat = B['bpm'] >= 100   # brand bertempo tenang tidak memakai drum
prog = [(57, 60, 64), (53, 57, 60), (48, 55, 64), (55, 59, 62)]; beats = int(round(dur / beat)); akhir = T['baris'][-1]['t0']
for i in range(beats):
    t = i * beat; ch = prog[(i // 4) % 4]
    if t > dur - 2 * beat: break
    if cepat and t < akhir:
        if i % 2 == 0: sfx.add(mus, kick(), t, .5)
        else: sfx.add(mus, sfx.bp(sfx.noise(.12), 1200, 6000) * sfx.env_exp(.12, .035), t, .16)
        sfx.add(mus, sfx.hp(sfx.noise(.05), 7000) * sfx.env_exp(.05, .012), t + beat / 2, .09, .2)
    if i % 4 in (0, 3) or (cepat and i % 4 == 1): sfx.add(mus, tone(ch[0] - 12, beat * .9, .3, [1, .5, .25]), t + (beat / 2 if i % 4 == 1 else 0), .22)
    for k in range(2): sfx.add(mus, tone(ch[(i + k) % 3] + 12, beat * 1.4, .32 if cepat else .6, [1, .35, .12]), t + k * beat / 2, .10, -.3 + .6 * k)
for k, m in enumerate((57, 60, 64, 69)): sfx.add(mus, tone(m, 2 * beat, .8, [1, .4, .15]), dur - 2 * beat, .10, (k - 1.5) * .3)   # akhir bersih
for L in T['baris'][1:]: sfx.add(fx, sfx.whoosh(.22), L['t0'] - .12, .10)
sfx.add(fx, sfx.pop(), akhir + .5, .25)
rms = lambda x: float(np.sqrt(np.mean(x[np.abs(x) > 1e-4] ** 2))) if np.any(np.abs(x) > 1e-4) else 0.0
duck = np.zeros(N)
for L in T['baris']:
    if not L['suara']: continue
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(HERE / L['suara']), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    y = sfx.compress(np.frombuffer(raw, np.float32).astype(float)); y *= .12 / max(rms(y), 1e-6); at = L['t0'] + .15
    sfx.add(vo, y, at); duck[int(max(0, at - .15) * SR): int((at + len(y) / SR + .2) * SR)] = 1
if os.environ.get('TANPA_MUSIK'): mus[:] = 0
else:
    mus *= .12 / max(rms(mus), 1e-6)   # sama keras dengan narasi, lalu diturunkan 15 dB di bawahnya
    k = int(.12 * SR); g = np.convolve(duck, np.ones(k) / k, 'same') if duck.any() else duck; mus *= (10 ** (-15 * g / 20))[:, None]
mix = mus + fx + vo; mix = np.stack([sfx.limit(mix[:, c]) for c in (0, 1)], 1)
sf.write(HERE / 'out/mix.wav', mix, SR); print('out/mix.wav', round(dur, 2), 'dtk')
