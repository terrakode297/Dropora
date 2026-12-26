<div align="center">
  <img src="assets/filee.png" alt="Logo Dropora" width="96">
  <h1>Dropora</h1>
  <p><strong>Alat file serbaguna, berjalan lokal di Windows.</strong></p>
  <p>Konversi, edit, kompres, dan kelola file dari satu aplikasi.</p>

  <p>
    <a href="https://github.com/terrakode297/Filee-Classic/releases/latest"><img src="https://img.shields.io/github/v/release/terrakode297/Filee-Classic?label=Rilis" alt="Rilis terbaru"></a>
    <img src="https://img.shields.io/badge/Windows-7%20SP1%20%7C%2010%20%7C%2011-2563eb" alt="Windows 7 SP1, Windows 10, dan Windows 11">
    <img src="https://img.shields.io/badge/Arsitektur-64--bit-64748b" alt="64 bit">
    <a href="LICENSE"><img src="https://img.shields.io/badge/Lisensi-AGPL--3.0-blue" alt="Lisensi AGPL 3.0"></a>
  </p>

  <p>
    <a href="https://github.com/terrakode297/Filee-Classic/releases/latest">Unduh versi terbaru</a>
    · <a href="#fitur">Fitur</a>
    · <a href="#instalasi">Instalasi</a>
    · <a href="#kompatibilitas">Kompatibilitas</a>
  </p>
</div>

---

## Sekilas

Dropora adalah aplikasi Windows untuk pekerjaan PDF, gambar, dokumen, media, dan arsip. File diproses secara lokal; aplikasi tidak mengunggahnya ke layanan web.

> **Dropora bukan proyek yang dibuat dari nol.** Kode sumbernya diambil dari [Filee karya KnifeLemon](https://github.com/KnifeLemon/Filee) (lisensi MIT), lalu diubah untuk Windows 7 sampai 11. Dropora (sebelumnya Lepasin dan Filee Classic) bukan rilis resmi Filee. Terima kasih kepada KnifeLemon dan para kontributor Filee.

## Tampilan

<div align="center">
  <img src="docs/screenshots/dropora-beranda.png" alt="Beranda Dropora dengan area seret file dan enam aksi cepat" width="49%">
  <img src="docs/screenshots/dropora-tema.png" alt="Galeri tema Dropora dengan pencarian dan kategori" width="49%">
  <img src="docs/screenshots/dropora-antrean.png" alt="Halaman Antrean Dropora" width="49%">
  <img src="docs/screenshots/dropora-tentang.png" alt="Halaman Tentang Dropora: versi, kemampuan, dan privasi" width="49%">
  <img src="docs/screenshots/dropora-menu-donut.png" alt="Menu Donut Dropora: kategori dan isi menu Konversi" width="80%">
</div>

### Progres proses

<div align="center">
  <img src="docs/screenshots/dropora-cincin.png" alt="Cincin proses Dropora di tujuh tema: persen berjalan, centang saat berhasil, dan kartu hasil" width="80%">
</div>

## Unduh

| Paket | Untuk | Unduhan |
| --- | --- | --- |
| **Installer** | Instalasi Windows biasa dan pembaruan versi | [Dropora_Setup.exe](https://github.com/terrakode297/Filee-Classic/releases/latest/download/Dropora_Setup.exe) |
| **Portable** | Jalankan dari folder atau USB tanpa instalasi | [Dropora_Portable_v1.5.1.zip](https://github.com/terrakode297/Filee-Classic/releases/latest/download/Dropora_Portable_v1.5.1.zip) |
| **Checksum** | Verifikasi file unduhan | [SHA256SUMS.txt](https://github.com/terrakode297/Filee-Classic/releases/latest/download/SHA256SUMS.txt) |

Installer dapat dipakai untuk memperbarui instalasi yang ada tanpa uninstall. Pengaturan pengguna tetap tersimpan.

> **Prasyarat Windows:** Paket ini tidak menyertakan DLL runtime Microsoft. Pasang Visual C++ Redistributable x64 yang cocok dari [Microsoft](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) sebelum menjalankan aplikasi. Windows 7 SP1 mungkin juga memerlukan pembaruan Universal CRT dari Microsoft Update Catalog.

## Fitur

### File dan gambar

- Konversi gambar, dokumen, media, dan arsip.
- Crop persegi, rasio tetap, **lingkaran** (latar transparan atau warna solid), ukuran cetak siap pakai (pasfoto, paspor, visa, 4R), dan perspektif. Ukuran dan rasio bisa ditentukan sendiri dalam px, cm, mm, atau inci, dan hasil bisa diskalakan tepat ke ukuran itu; dengan zoom, undo/redo, serta terapkan ke banyak gambar.
- Edit gambar: resize, putar, balik, warna, blur, pixelate, anotasi, dan watermark.
- Kompres gambar dengan prioritas kualitas atau ukuran, serta pratinjau batch dan pemeriksaan benturan nama.
- Geser tanggal EXIF foto JPG tanpa kompresi ulang.
- **Cek komputer**: pemasang dan halaman **Mesin** menulis fitur mana yang didukung, lambat, atau tidak didukung. Yang tidak didukung otomatis tidak dipasang.
- **Hapus latar foto (AI)** tanpa internet, dan tutup email atau nomor yang terbaca di gambar.
- **Tanda tangan PDF**, bersihkan data pribadi, rapikan scan, PDF/A, dan beberapa halaman per lembar.
- E-book, XPS, email (EML), EPS, LaTeX, dan ODT, serta edit metadata.
- **OCR offline** (Indonesia dan Inggris): ambil teks dari gambar atau scan, atau buat PDF yang bisa dicari tanpa mengubah tampilannya.
- Preset pribadi untuk gambar, PDF, dokumen, video, dan audio: kualitas, ukuran, potong tengah atau lingkaran, putar, balik, hitam putih, warna latar, DPI, folder hasil, dan pola nama file.
- Banyak gambar diproses bersamaan sesuai jumlah inti prosesor dan RAM.
- Pemrosesan batch, halaman antrean yang bisa diurutkan, riwayat dengan thumbnail, dan folder pantau dengan perlindungan agar hasil tidak diproses berulang.
- Progres langsung, pembatalan proses, status berhasil/gagal, dan tombol buka folder hasil.
- Cincin progres mengisi sampai 100% dan berubah menjadi centang hijau saat berhasil.

### PDF dan dokumen

- Gabung, pisah, putar, susun, lindungi, buka kunci, beri watermark, dan kompres PDF.
- Ekspor PDF ke gambar dan format dokumen yang didukung.
- Konversi dokumen Office menggunakan Microsoft Office/WPS atau LibreOffice yang tersedia.

### Media dan alat lain

- Konversi serta potong video/audio memakai FFmpeg. FFmpeg dapat dipasang sekali klik di halaman **Mesin**; versinya dipilih menurut Windows dan SHA-256-nya diperiksa sebelum dipakai.
- Halaman **Mesin** membaca Windows, RAM, prosesor, dan sisa disk, lalu menandai fitur opsional yang cocok, lambat, atau tidak didukung. Data ini tidak dikirim ke mana pun.
- Buat dan ekstrak arsip; tersedia enkripsi, pemecahan volume, serta pemeriksaan integritas.
- Isi Menu Donut bisa disusun dengan menyeret dan disembunyikan lewat **Menu Donut > Susun Menu**.
- Menu Donut dua sisi yang bisa dibuka langsung ke pilihan format, pintasan Explorer, CLI, berbagi QR lokal, dan pemeriksaan pembaruan.

### Tema

Tersedia 66 tema, masing-masing dengan mode terang dan gelap: Modern & Kaca, Neon & Cyber, gaya Windows/macOS/Linux, Superhero, Anime, Elegan, Alam, Suasana & Musim, dan Editor Populer. Setiap tema punya transisi halaman sendiri, dan sebagian besar punya animasi latar khas seperti kelopak bunga, hujan, salju, petir, atau grid neon.

Animasi latar berhenti sendiri saat jendela tidak aktif, saat ada proses berjalan, atau saat PC terlalu lambat. Semua animasi bisa dimatikan di halaman **Tema**, dan **Mode hemat performa** juga mematikan efek kaca. Karakter dan logo pihak lain tidak dipakai; sumber palet warna ada di [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Palet sendiri dapat ditaruh sebagai `theme.json` di folder pengaturan, dengan format yang sama seperti [Filee](https://github.com/KnifeLemon/Filee/blob/main/docs/CUSTOM-THEMES.md). Token desain terpusat ada di `filee_core/theme_tokens.py` dan `assets/themes/`.

## Instalasi

1. Unduh **Dropora_Setup.exe** dari bagian [Rilis](https://github.com/terrakode297/Filee-Classic/releases/latest).
2. Jalankan installer dan ikuti petunjuknya.
3. Untuk versi portable, ekstrak ZIP lalu jalankan `Dropora.exe`.

Dropora memeriksa versi baru sekali sehari lewat GitHub; pemeriksaan ini bisa dimatikan di halaman **Tentang**. Tombol **Perbarui** mengunduh installer, mencocokkan SHA-256 dari `SHA256SUMS.txt` pada rilis, lalu memasangnya. Pengaturan dan pilihan pengguna tetap tersimpan. Versi portable diperbarui manual dari halaman rilis.

Saat dicopot, Dropora menanyakan apakah data (pengaturan, riwayat, preset, dan mesin tambahan) disimpan atau dihapus. File hasil konversi tidak pernah dihapus.

> Setiap rilis perlu menyertakan `Dropora_Setup.exe` dan `SHA256SUMS.txt`, karena pembaruan otomatis memakai keduanya.

## Kompatibilitas

- **Target:** Windows 7 SP1 64-bit, Windows 10 64-bit, dan Windows 11 64-bit.
- **Build:** Python 3.8.10 64-bit dan PyQt5 dengan paket Qt untuk kompatibilitas Windows 7.
- Paket yang tersedia saat ini menargetkan sistem 64-bit.
- Pengguna melaporkan uji manual berhasil pada Windows 7 SP1. Versi runtime dan konfigurasi mesin uji tidak tercatat dalam audit ini.

## Bangun dari source

Siapkan Python 3.8.10 64-bit, lalu jalankan:

```bat
build_win7_venv.bat
```

Skrip membuat lingkungan virtual baru dari `requirements-win7.lock.txt`, menyalin notice lisensi dari paket yang terpasang, menjalankan suite tes, membangun paket, dan menghasilkan checksum. Jangan mengubah pin lock tanpa audit dan uji Windows yang sesuai. Untuk menjalankan tes saja:

```bat
python tests\run_all_tests.py
```

## Lisensi dan sumber

Source dan build Dropora dalam revisi ini dilisensikan di bawah **AGPL-3.0-only** karena dependensi runtime GPL/AGPL yang dibundel. Dropora adalah modifikasi dari Filee; atribusi dan teks MIT dari [KnifeLemon/Filee](https://github.com/KnifeLemon/Filee) dipertahankan di [LICENSES/FILEE-UPSTREAM-MIT.txt](LICENSES/FILEE-UPSTREAM-MIT.txt). Notice komponen, lisensi yang dibundel, dan catatan sumber ada di [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Ketentuan AGPL pada revisi ini berlaku untuk rilis berikutnya. Aset rilis v1.0.2 yang sudah diterbitkan sebelumnya tidak diubah secara retroaktif oleh pembaruan ini.
