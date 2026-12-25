# Film untuk lamonte.id dan brand lain

Berlaku setiap kali user menyebut brand atau domainnya. Panduan ini mengalahkan `DIRECTOR.md`, `TECHNIQUE.md` dan `STYLE.md` bila berbeda; selebihnya ikuti alur `AGENTS.md`.

## Sumber data

- Identitas, klaim dan arahan suara tiap brand ada di skill **`konten-brand`** (diringkas dari folder Drive **BRAND INFO**). `tools/brand.py` membacanya langsung, jadi pembaruan skill otomatis terpakai.
- **Repo ini publik.** Data brand, logo, naskah dan film tidak di-commit. `films/`, `.brand/` dan `.tools/` sudah diabaikan git.
- Tanpa skill itu: isi `.brand/brands/<domain>/brand.md` dan `MOTION.md`, atau set `LEMO_BRANDS`.
- Bila isi Drive lebih baru dari skill, ikuti Drive dan beri tahu user bahwa skill perlu diperbarui.

## Alur

```sh
sh plugin/skills/lemo-opuscar/scripts/setup.sh deps
python3 tools/brand.py daftar
python3 tools/brand.py baru lamonte.id stok-grosir --style swiss-motion --topik stok-grosir --kanal reels
python3 tools/brand.py logo stok-grosir <file logo dari Drive>
CEPAT=1 sh films/stok-grosir/build.sh
sh films/stok-grosir/build.sh
```

1. **Brief.** Tanya sekali: topik, style, kanal, bukti untuk angka, foto produk, sumber suara. Yang tidak dijawab memakai bawaan di bawah.
2. **Proyek.** `baru` menyalin panduan brand, font (Google Fonts), warna dan naskah contoh ke `films/<proyek>/`.
3. **Logo.** Unduh lewat konektor Drive (cari `BRAND INFO` → domain → LOGO), lalu pasang dengan `logo`. Pakai `--gelap` untuk versi di latar gelap. Logo tidak digambar ulang, diregangkan atau diganti warnanya. Belum ada file: laporkan.
4. **Naskah.** Tiga hook, pilih satu. Sunting `naskah.json`: `teks` = narasi, `layar` = teks layar singkat (kosong = sama dengan narasi), `sumber` = bukti untuk angka atau klaim, `ketukan` = panjang adegan dalam ketukan (opsional; bawaan dihitung dari narasi dan waktu baca). Hook di layar maksimal sekitar 30 huruf agar selesai dibaca dalam 3–4 detik.
5. **Film.** `index.html` bawaan hanya **animatik** untuk mengunci naskah dan waktu. Untuk film jadi, tulis `TREATMENT.md`, lalu ganti isi `#panggung` dan `gambar(t)` dengan dunia visual dari `STYLE.md`. Animatik boleh dikirim apa adanya hanya bila user meminta draf cepat; sebutkan bahwa itu animatik.
6. **Periksa.** `build.sh` menutup dengan `periksa` dan menulis `PERIKSA.md`. Jangan menyerahkan hasil TAHAN atau REVISI tanpa menyebutkan alasannya. Lihat juga lembar kontak `out/kontak.jpg`; pemeriksaan otomatis tidak menilai visual, produk, talent atau musik.

## Bawaan

| Hal | Ketentuan |
| --- | --- |
| Video | 1080 × 1920, 30 fps, H.264, sekitar 25 detik, −14 LUFS |
| Zona aman | Atas 220, bawah 420, kanan 140, kiri 60 px kosong dari teks penting (`?aman=1` menampilkannya) |
| Bahasa | Dari `brand.md`: Indonesia, atau Inggris untuk brand yang memintanya |
| Tempo | BPM dari `MOTION.md`; potongan jatuh di ketukan |
| Musik | 15 dB di bawah narasi. `TANPA_MUSIK=1` pada `mix.py` untuk versi tanpa musik |
| Domain dalam narasi | Dibaca "dot" (otomatis di `out/lines.json`, field `say`); teks layar memakai domain asli |
| Nama file | `YYYY-MM-DD_domain_topik_kanal_v01_DRAF.mp4`; status, versi dan tanggal diubah di `brand.json` |

**Suara.** Simpan sebagai `voices/<id>.wav` atau `.mp3`. Pilihannya: rekaman sendiri; ElevenLabs lewat konektor (memakai kredit user, kirim teks `say`); atau `SUARA=edge` (edge-tts, suara `id-ID-GadisNeural` / `id-ID-ArdiNeural`, butuh akses ke `speech.platform.bing.com`, dan ketentuan komersialnya harus dicek). Kokoro tidak punya suara Indonesia. ElevenLabs yang sudah teruji di alur ini: model `eleven_v4`, suara Saza (`qslYR2r25wG4TMeLjFkY`, perempuan, Indonesia), satu panggilan dan satu take per baris; unduh lewat `fallback_download_url` bila host utama diblokir, lalu dengarkan manual, terutama nama brand dan "dot id". `creative_transcribe_audio` pada node hasil TTS tampaknya hanya mengembalikan teks dan waktu dari TTS itu sendiri, jadi bukan bukti pelafalan. Untuk `asr_check.py`, pakai `--lang id`. Tulis sumber suara di `CREDITS`.

## Menggabungkan style dan brand

| Dari brand | Dari `STYLE.md` |
| --- | --- |
| Warna (satu latar, satu teks, satu aksen per layar), font judul dan teks, logo di akhir, nada bicara, BPM | Bahan, tekstur, cara menggambar, gerak, kamera, native move, transisi |

- Struktur gelap-terang style dipertahankan; warna brand masuk sebagai aksen lebih dulu. Style yang esensinya terikat pada warna sendiri (misalnya `papercut-red`, `blueprint`) hanya dipakai bila cocok dengan palet brand; bila tidak, usulkan style lain.
- **Foto produk tidak diubah** warna, motif, panjang atau potongannya. Jangan menggambar produk yang dijual sebagai pengganti foto SKU; ilustrasi umum boleh bila jelas bukan produk tertentu.
- Bila `brand.md` menunjuk skill video lain, skill itu untuk video rutin. Pustaka ini dipakai bila user meminta salah satu style-nya. Tidak jelas: tanya.
- Peta, termasuk rute pengiriman, tetap mengikuti `DIRECTOR.md` §13.

Style awal menurut jenis konten (usulan; user boleh memilih yang mana saja dari 99):

| Konten | Style |
| --- | --- |
| Edukasi, daftar cek, grosir | `swiss-motion`, `pictogram-motion`, `whiteboard` |
| Pakaian anak, keluarga | `crayon-book`, `watercolor`, `paper-popup` |
| Bahan, jahitan, produksi, QC | `instruction-manual`, `teardown`, `assembly-line-diagram` |
| Logistik, impor | `transit-map`, `map-explainer`, `iso-infographic` |
| Teknologi, AI, demo aplikasi | `dark-keynote`, `desktop-flythrough`, `hologram-hud` |
| Modal, data, laporan | `dataviz`, `engraving`, `spreadsheet` |
| Yayasan, sosial | `paper-lantern`, `gilded-illumination`, `shadow-puppet` |
| Brand premium, sourcing global | `art-deco`, `pen-plotter`, `double-exposure` |

## Batas

- Harga, stok, spesifikasi, kapasitas, sertifikat, testimoni: hanya dari user atau katalog aktif. Tidak ada: tulis `[perlu data]` (hasil `periksa` menjadi TAHAN).
- Status TAHAN PUBLIKASI di `brand.md`: draf internal saja; label "DRAF INTERNAL" dibakar ke video dan tidak dilepas.
- Hasil selalu DRAF sampai PIC menyetujui. Jangan mengunggah, menjadwalkan atau mengirim tanpa perintah user.
- Film adalah milik user: tanpa kredit atau watermark LemoLab. Isi pustaka (`*.md`) berlisensi CC BY-NC: boleh dipakai membuat film komersial sendiri, tidak boleh dijual atau dijadikan layanan (`LICENSE`).
