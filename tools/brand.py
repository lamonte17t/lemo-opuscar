#!/usr/bin/env python3
"""Film untuk brand: menyambungkan identitas brand (skill konten-brand) ke alat render pustaka ini. Panduan: BRAND.md

    python3 tools/brand.py daftar                                    brand yang tersedia dan statusnya
    python3 tools/brand.py baru <domain> <proyek> [--style slug] [--topik t] [--kanal reels]
                                                                     buat films/<proyek>/ siap render (naskah contoh dari brand.md)
    python3 tools/brand.py logo <proyek> <file.png|jpg> [--gelap]    pasang logo asli (--gelap = versi untuk latar gelap)
    python3 tools/brand.py susun <proyek>                            naskah.json + voices/ -> out/timeline.json, cues.json, lines.json
    python3 tools/brand.py periksa <proyek>                          LULUS / REVISI / TAHAN (exit 0 / 1 / 2)
    python3 tools/brand.py ffmpeg                                    pasang ffmpeg 7+ lokal di .tools/ bila sistem lebih lama

Data brand TIDAK disimpan di repo (repo publik). Dicari di: $LEMO_BRANDS, <repo>/.brand/brands, lalu skill konten-brand di ~/.claude.
Hanya memakai pustaka standar Python."""
import argparse, datetime, glob, json, math, os, re, shutil, subprocess, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TPL = ROOT / 'tools' / 'brand-template'
W, H, FPS = 1080, 1920, 30
# Klaim yang ditahan sampai ada bukti (Panduan AI Creator bagian 07)
KLAIM = ['pasti untung', 'dijamin', 'jaminan', 'bebas risiko', 'tanpa risiko', 'termurah', 'terbaik', 'nomor satu', 'no. 1', '100%',
         'antialergi', 'anti alergi', 'imbal hasil', 'pasti cair', 'iso 9001', 'bersertifikat', 'guaranteed', 'risk-free', 'certified', 'cheapest']


def die(m, code=1): print('brand.py: ' + m, file=sys.stderr); sys.exit(code)


def brands_dir():
    env = os.environ.get('LEMO_BRANDS')
    if env:
        if not Path(env).is_dir(): die(f'LEMO_BRANDS={env} bukan folder')
        return Path(env)
    home = Path.home() / '.claude'
    cand = [ROOT / '.brand' / 'brands', home / 'skills' / 'konten-brand' / 'brands']
    cand += [Path(p) for p in sorted(glob.glob(str(home / 'plugins' / '**' / 'konten-brand' / 'brands'), recursive=True), key=os.path.getmtime, reverse=True)]
    for c in cand:
        if c.is_dir() and any(c.glob('*/brand.md')): return c
    die('data brand tidak ditemukan. Pasang skill konten-brand, atau isi .brand/brands/<domain>/{brand.md,MOTION.md}, atau set LEMO_BRANDS.')


def field(md, name):
    m = re.search(rf'^- \*\*{re.escape(name)}:\*\*\s*(.+)$', md, re.M)
    v = m.group(1).strip() if m else ''
    return '' if v == '-' or v.startswith('belum ada') else v


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def contrast(a, b):
    a, b = sorted((lum(a), lum(b)), reverse=True); return (a + .05) / (b + .05)


def sat(h):
    c = [int(h[i:i + 2], 16) for i in (1, 3, 5)]; return (max(c) - min(c)) / 255


def roles(palette, motion, brand_md):
    """Satu latar, satu teks, satu aksen. Latar gelap hanya bila arahan gambarnya menyebut gelap."""
    pal = palette or ['#FFFFFF', '#000000']
    light, dark = next((c for c in pal if lum(c) > .8), max(pal, key=lum)), min(pal, key=lum)   # urutan palet = prioritas brand
    gelap = bool(re.search(r'layar gelap|latar gelap|nocturnal', motion, re.I))
    bg, ink = (dark, light) if gelap else (light, dark)
    # aksen: warna paling jenuh di palet; bila paletnya netral, aksen yang disebut eksplisit di brand.md
    acc = max(pal, key=sat)
    if sat(acc) < .2:
        m = re.search(r'aksen[^#\n]{0,30}(#[0-9A-Fa-f]{6})', brand_md); acc = m.group(1).upper() if m else ink
    on = max(('#FFFFFF', '#000000', light, dark), key=lambda c: contrast(c, acc))
    return dict(bg=bg, ink=ink, accent=acc, onAccent=on)


def load(domain):
    d = brands_dir() / domain
    if not (d / 'brand.md').exists(): die(f"brand '{domain}' tidak ada. Pilihan: " + ', '.join(sorted(p.parent.name for p in brands_dir().glob('*/brand.md'))))
    b, m = (d / 'brand.md').read_text('utf-8'), (d / 'MOTION.md').read_text('utf-8') if (d / 'MOTION.md').exists() else ''
    pal = [h.upper() for h in re.findall(r'#[0-9A-Fa-f]{6}', field(m, 'Warna'))]
    title = re.search(r'^# (.+?)(?: — .*)?$', b, re.M)
    bpm = re.search(r'\d+', field(m, 'Tempo'))
    fonts = [f for f in (field(m, 'Font utama'), field(m, 'Font kedua')) if f]
    return dict(domain=domain, nama=title.group(1) if title else domain, tagline=field(b, 'Tagline'),
                lang='en' if field(b, 'Bahasa konten').lower().startswith('inggris') else 'id',
                tahan='TAHAN PUBLIKASI' in b, palet=pal, warna=roles(pal, m, b), fonts=fonts,
                bpm=int(bpm.group()) if bpm else 100, logo_info=field(b, 'Logo (folder BRAND INFO)')), b, d


def sample_script(md):
    """Baris '- 00–03 ...' di bagian 'Contoh naskah' -> [(peran, kalimat)]"""
    sec = re.search(r'^## Contoh naskah[^\n]*\n(.*?)(?=^## |\Z)', md, re.M | re.S)
    rows = re.findall(r'^- \d\d[–-]\d\d (.+)$', sec.group(1), re.M) if sec else []
    out = []
    for i, r in enumerate(rows):
        role = 'hook' if i == 0 else 'cta' if i == len(rows) - 1 else 'isi'
        parts = [r] if role != 'isi' else re.split(r'(?<=[.?!])\s+', r)
        out += [(role, p.strip()) for p in parts if p.strip()]
    return out


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/4.0'}), timeout=30) as r: return r.read()


def fetch_fonts(fams, dest):
    """Google Fonts (OFL), disimpan lokal. Bobot yang tidak dimiliki keluarga itu dilewati. -> (css, keluarga yang gagal)"""
    css, bad = [], []; dest.mkdir(parents=True, exist_ok=True)
    for fam in fams:
        ok = 0
        for w in (400, 700, 900):
            slug = re.sub(r'\W+', '', fam) + f'-{w}'
            try:
                sheet = get(f'https://fonts.googleapis.com/css2?family={urllib.parse.quote_plus(fam)}:wght@{w}').decode()
                url = re.search(r'url\((https://[^)]+)\)', sheet).group(1); ext = url.rsplit('.', 1)[-1]
                (dest / f'{slug}.{ext}').write_bytes(get(url)); ok += 1
                css.append(f"@font-face{{font-family:'{fam}';font-weight:{w};font-display:block;src:url(fonts/{slug}.{ext})}}")
            except urllib.error.HTTPError as e:
                if e.code != 400: print(f'  font {fam} {w}: {e}', file=sys.stderr)
            except Exception as e: print(f'  font {fam} {w}: {e}', file=sys.stderr)
        if not ok: bad.append(fam)
    return '\n'.join(css), bad


def proj(p):
    q = Path(p)
    if (q / 'brand.json').exists(): return q.resolve()
    if (ROOT / 'films' / p / 'brand.json').exists(): return ROOT / 'films' / p
    die(f"'{p}' bukan proyek brand (brand.json tidak ada). Buat dengan: python3 tools/brand.py baru <domain> <proyek>")


def rj(p): return json.loads(Path(p).read_text('utf-8'))
def wj(p, o): Path(p).parent.mkdir(parents=True, exist_ok=True); Path(p).write_text(json.dumps(o, ensure_ascii=False, indent=1) + '\n', 'utf-8')


def cmd_daftar(a):
    for p in sorted(brands_dir().glob('*/brand.md')):
        b, _, _ = load(p.parent.name)
        print(f"{b['domain']:24} {'TAHAN' if b['tahan'] else 'aktif':6} {b['lang']}  {b['bpm']:3} BPM  aksen {b['warna']['accent']}  {', '.join(b['fonts']) or '(font belum ada)'}")


def cmd_baru(a):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', a.proyek): die('nama proyek: huruf kecil, angka, tanda hubung')
    if a.style and not (ROOT / 'styles' / a.style / 'STYLE.md').exists(): die(f"style '{a.style}' tidak ada (lihat styles/README.md)")
    b, md, src = load(a.domain); d = ROOT / 'films' / a.proyek
    if d.exists(): die(f'{d} sudah ada; tidak ditimpa')
    d.mkdir(parents=True)
    b.update(style=a.style or '', topik=a.topik or a.proyek, kanal=a.kanal, versi=1, status='DRAF', tanggal=datetime.date.today().isoformat())
    for f in ('brand.md', 'MOTION.md'):
        if (src / f).exists(): shutil.copy(src / f, d / f)
    std = src.parent.parent / 'references' / 'standar.md'
    if std.exists(): shutil.copy(std, d / 'standar.md')
    for f in TPL.iterdir():
        if f.is_file(): shutil.copy(f, d / f.name)
    css, bad = fetch_fonts(b['fonts'], d / 'fonts')
    w = b['warna']; fam = lambda i: f"'{b['fonts'][min(i, len(b['fonts']) - 1)]}',sans-serif" if b['fonts'] else 'sans-serif'
    (d / 'brand.css').write_text(f"{css}\n:root{{--bg:{w['bg']};--ink:{w['ink']};--accent:{w['accent']};--on-accent:{w['onAccent']};--judul:{fam(0)};--isi:{fam(1)}}}\n", 'utf-8')
    rows, n = [], {}
    for role, t in sample_script(md) or [('hook', '[isi hook]'), ('isi', '[isi]'), ('cta', '[satu CTA]')]:
        n[role] = n.get(role, 0) + 1; rows.append(dict(id=f'{role}{n[role]}', peran=role, teks=t, layar='', sumber=''))
    wj(d / 'brand.json', b)
    wj(d / 'naskah.json', dict(suara='en-US-AriaNeural' if b['lang'] == 'en' else 'id-ID-GadisNeural', baris=rows, caption=''))
    (d / 'CREDITS').write_text('Font (SIL OFL, Google Fonts): ' + (', '.join(b['fonts']) or '-') + '\nMusik: sintesis asli dari mix.py, tanpa sampel.\nSuara: [isi: rekaman sendiri / ElevenLabs / edge-tts, beserta paket dan hak pakainya]\n', 'utf-8')
    print(f"✓ {d}")
    if bad: print('! font tidak tersedia di Google Fonts, jangan diganti diam-diam: ' + ', '.join(bad))
    if b['tahan']: print('! STATUS TAHAN PUBLIKASI: hanya draf internal, label dibakar ke video')
    print(f"  logo: {b['logo_info'] or 'belum ada'}")
    local = [p for p in glob.glob(str(Path.home() / f"Library/CloudStorage/GoogleDrive-*/**/BRAND INFO/{a.domain}/**/*.png"), recursive=True)]
    if local: print('  ditemukan di Drive lokal:\n    ' + '\n    '.join(local))
    print(f"  lalu: python3 tools/brand.py logo {a.proyek} <file>  ·  sunting naskah.json  ·  sh films/{a.proyek}/build.sh")


def cmd_logo(a):
    d = proj(a.proyek); f = Path(a.file)
    if not f.exists(): die(f'{f} tidak ada')
    ext = {b'\x89PNG': 'png', b'\xff\xd8\xff': 'jpg'}.get(next((s for s in (b'\x89PNG', b'\xff\xd8\xff') if f.read_bytes().startswith(s)), None))
    if not ext: die('logo harus PNG atau JPEG')
    key = 'gelap' if a.gelap else 'terang'
    (d / 'aset').mkdir(exist_ok=True); name = f'logo-{key}.{ext}'; shutil.copy(f, d / 'aset' / name)
    b = rj(d / 'brand.json'); b.setdefault('logo', {})[key] = 'aset/' + name; wj(d / 'brand.json', b)
    print(f"✓ {name}" + ('  (JPEG tidak transparan: pakai di latar yang sama dengan warna dasarnya)' if ext == 'jpg' else ''))


def spoken(t, lang):
    """Domain dibaca 'dot'; teks layar dan subtitle tetap memakai domain asli."""
    t = re.sub(r'\b([A-Za-z][\w-]*)\.co\.id\b', r'\1 dot co dot id' if lang == 'en' else r'\1 dot kodot aidi', t)
    return re.sub(r'\b([A-Za-z][\w-]*)\.(id|com|sg|org)\b', r'\1 dot \2', t)


def probe(f, *args):
    r = subprocess.run(['ffprobe', '-v', 'error', *args, '-of', 'json', str(f)], capture_output=True, text=True)
    return json.loads(r.stdout or '{}') if r.returncode == 0 else {}


def voice(d, i):
    return next((d / 'voices' / f'{i}.{e}' for e in ('wav', 'mp3', 'm4a') if (d / 'voices' / f'{i}.{e}').exists()), None)


def cmd_susun(a):
    d = proj(a.proyek); b, n = rj(d / 'brand.json'), rj(d / 'naskah.json'); t, out = 0.0, []
    ids = [L['id'] for L in n['baris']]
    if len(set(ids)) != len(ids): die('id di naskah.json harus unik')
    beat = 60 / b['bpm']
    for L in n['baris']:
        v = voice(d, L['id']); vd = float(probe(v, '-show_entries', 'format=duration').get('format', {}).get('duration', 0)) if v else 0
        baca = len(re.sub(r'\s', '', L.get('layar') or L['teks'])) / 15 + 1.5 + .5   # aturan readcheck + waktu animasi masuk
        need = max(baca, vd + .6, 1.8) + (1.5 if L['peran'] == 'cta' else 0)
        dur = math.ceil(need / beat - 1e-6) * beat   # potongan selalu jatuh di ketukan
        if L.get('ketukan'):   # panjang yang ditetapkan sutradara, dalam ketukan
            dur = L['ketukan'] * beat
            if dur < vd + .3: die(f"{L['id']}: {L['ketukan']} ketukan ({dur:.2f} dtk) lebih pendek dari narasi ({vd:.2f} dtk)")
        out.append(dict(L, t0=round(t, 4), t1=round(t + dur, 4), suara=str(v.relative_to(d)) if v else '', vd=round(vd, 3))); t += dur
    wj(d / 'out' / 'timeline.json', dict(dur=round(t, 4), beat=beat, baris=out))
    wj(d / 'out' / 'cues.json', [dict(t0=L['t0'] + .1, t1=min(L['t1'] - .05, L['t0'] + max(L['vd'] + .7, L['t1'] - L['t0'] - .05)), text=lines2(L['teks'])) for L in out])
    wj(d / 'out' / 'lines.json', [dict(id=L['id'], text=L['teks'], say=spoken(L['teks'], b['lang']), asr=spoken(L['teks'], b['lang'])) for L in out])
    print(f"{len(out)} baris, {t:.1f} dtk, suara {sum(1 for L in out if L['suara'])}/{len(out)}, {sum(len(L['teks'].split()) for L in out)} kata")


def lines2(t):
    """Subtitle paling banyak dua baris, dipotong dekat tengah."""
    if len(t) <= 42: return t
    sp = [m.start() for m in re.finditer(' ', t)]; k = min(sp, key=lambda i: abs(i - len(t) / 2)); return t[:k] + '\n' + t[k + 1:]


def film_name(b): return f"{b['tanggal']}_{b['domain']}_{b['topik']}_{b['kanal']}_v{b['versi']:02d}_{b['status']}"


def cmd_nama(a): print(film_name(rj(proj(a.proyek) / 'brand.json')))


def cmd_periksa(a):
    d = proj(a.proyek); b, n = rj(d / 'brand.json'), rj(d / 'naskah.json'); R = []
    def add(s, asp, why): R.append((s, asp, why))
    add('TAHAN' if b['tahan'] else 'LULUS', 'Status brand', 'brand.md: TAHAN PUBLIKASI, draf internal saja' if b['tahan'] else 'aktif')
    alltext = [(L['id'], L['teks'] + ' ' + L.get('layar', ''), L.get('sumber')) for L in n['baris']] + [('caption', n.get('caption', ''), n.get('sumber_caption'))]
    ph = [i for i, t, _ in alltext if re.search(r'\[[^\]]+\]', t)]
    add('TAHAN' if ph else 'LULUS', 'Data kosong', 'masih ada [..] di: ' + ', '.join(ph) if ph else 'tidak ada')
    kl = [f'{i}: "{k}"' for i, t, s in alltext for k in KLAIM if k in t.lower() and not s]
    add('TAHAN' if kl else 'LULUS', 'Klaim', '; '.join(kl) + ' tanpa sumber' if kl else 'tidak ada klaim terlarang')
    ang = [i for i, t, s in alltext if re.search(r'\d', t) and not s]
    add('REVISI' if ang else 'LULUS', 'Angka', 'isi field "sumber" untuk: ' + ', '.join(ang) if ang else 'semua angka bersumber')
    cta = sum(L['peran'] == 'cta' for L in n['baris']); add('LULUS' if cta == 1 else 'REVISI', 'CTA', f'{cta} CTA (harus satu)')
    add('LULUS' if n.get('caption') else 'REVISI', 'Caption', 'terisi' if n.get('caption') else 'kosong')
    lg = b.get('logo', {}); need = 'terang' if lum(b['warna']['bg']) > .4 else 'gelap'
    add('LULUS' if need in lg else 'REVISI', 'Logo', lg.get(need) or f'logo asli untuk latar {need} belum dipasang')
    c = contrast(b['warna']['bg'], b['warna']['ink']); add('LULUS' if c >= 4.5 else 'REVISI', 'Kontras', f'teks/latar {c:.1f}:1')
    css = (d / 'brand.css').read_text('utf-8'); miss = [f for f in b['fonts'] if f"font-family:'{f}'" not in css]
    add('REVISI' if miss or not b['fonts'] else 'LULUS', 'Font', 'tidak tersedia: ' + (', '.join(miss) or 'font resmi belum ada') if miss or not b['fonts'] else ', '.join(b['fonts']))
    ok = set(b['palet']) | set(b['warna'].values()) | {'#FFFFFF', '#000000'}
    asing = sorted({h.upper() for f in [*d.glob('*.html'), *d.glob('*.js')] for h in re.findall(r'#[0-9A-Fa-f]{6}\b', f.read_text('utf-8'))} - ok)
    add('REVISI' if asing else 'LULUS', 'Palet', f'{len(asing)} warna di luar palet (untuk ilustrasi, PIC yang memutuskan): ' + ', '.join(asing[:12]) if asing else 'sesuai')
    cred = (d / 'CREDITS').read_text('utf-8') if (d / 'CREDITS').exists() else ''
    add('REVISI' if not cred or ('[isi' in cred and any(voice(d, L['id']) for L in n['baris'])) else 'LULUS', 'Hak pakai', 'CREDITS')
    mp4 = d / (film_name(b) + '.mp4')
    if mp4.exists():
        s = probe(mp4, '-show_entries', 'stream=codec_name,codec_type,width,height,r_frame_rate:format=duration')
        v = next((x for x in s.get('streams', []) if x['codec_type'] == 'video'), {}); num, den = map(int, v.get('r_frame_rate', '0/1').split('/'))
        good = v.get('codec_name') == 'h264' and (v.get('width'), v.get('height')) == (W, H) and abs(num / den - FPS) < .01 and any(x['codec_type'] == 'audio' for x in s['streams'])
        add('LULUS' if good else 'REVISI', 'Format', f"{v.get('codec_name')} {v.get('width')}x{v.get('height')} {num / den:g} fps, {float(s['format']['duration']):.1f} dtk")
        stale = [f for f in ('naskah.json', 'index.html', 'brand.css', 'brand.json') if (d / f).stat().st_mtime > mp4.stat().st_mtime]
        if stale: add('REVISI', 'Versi', 'berubah setelah render, jalankan build.sh lagi: ' + ', '.join(stale))
    else: add('REVISI', 'Format', f'{mp4.name} belum dirender')
    add('TAHAN', 'Persetujuan PIC', 'wajib oleh manusia: nama, tanggal, versi') if b['status'] == 'DRAF' else add('LULUS', 'Persetujuan PIC', b['status'])
    for s, asp, why in R: print(f'{s:7} {asp:16} {why}')
    (d / 'PERIKSA.md').write_text('| Hasil | Aspek | Alasan |\n| --- | --- | --- |\n' + ''.join(f'| {s} | {x} | {w} |\n' for s, x, w in R), 'utf-8')
    mesin = [s for s, x, _ in R if x != 'Persetujuan PIC']
    akhir = 'TAHAN' if 'TAHAN' in mesin else 'REVISI' if 'REVISI' in mesin else 'SIAP DITINJAU PIC'
    print('=> ' + akhir + '  (kesan visual, produk, talent dan musik tetap diperiksa manual: standar.md)'); sys.exit({'TAHAN': 2, 'REVISI': 1}.get(akhir, 0))


def cmd_ffmpeg(a):
    """mux.sh butuh ffmpeg 7+; Ubuntu 24.04 membawa 6.1. Biner dari paket PyPI imageio-ffmpeg (ffprobe sistem tetap dipakai)."""
    def ver(x):
        try: return int(re.search(r'version n?(\d+)', subprocess.run([x, '-version'], capture_output=True, text=True).stdout).group(1))
        except Exception: return 0
    link = ROOT / '.tools' / 'bin' / 'ffmpeg'
    if ver('ffmpeg') >= 7 or ver(str(link)) >= 7: return print('✓ ffmpeg 7+ sudah ada')
    if not shutil.which('ffprobe'): die('ffprobe tidak ada: pasang paket ffmpeg sistem dulu')
    tgt = ROOT / '.tools' / 'py'; uv = shutil.which('uv')
    subprocess.run(([uv, 'pip', 'install'] if uv else [sys.executable, '-m', 'pip', 'install']) + ['-q', '--target', str(tgt), 'imageio-ffmpeg'], check=True)
    exe = next((tgt / 'imageio_ffmpeg' / 'binaries').glob('ffmpeg*')); link.parent.mkdir(parents=True, exist_ok=True)
    link.unlink(missing_ok=True); link.symlink_to(exe)
    if ver(str(link)) < 7: die('ffmpeg yang terpasang masih di bawah versi 7')
    print(f'✓ {link}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest='c', required=True)
    sp.add_parser('daftar'); sp.add_parser('ffmpeg')
    p = sp.add_parser('baru'); p.add_argument('domain'); p.add_argument('proyek'); p.add_argument('--style'); p.add_argument('--topik'); p.add_argument('--kanal', default='reels')
    p = sp.add_parser('logo'); p.add_argument('proyek'); p.add_argument('file'); p.add_argument('--gelap', action='store_true')
    for c in ('susun', 'nama', 'periksa'): sp.add_parser(c).add_argument('proyek')
    a = ap.parse_args(); globals()['cmd_' + a.c](a)


if __name__ == '__main__': main()
