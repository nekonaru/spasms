<div align="center">
  <h1>Spasms: CLI Broadcast WhatsApp via Fonnte</h1>
  <p><b>Broadcast pesan WhatsApp ke kontak yang sudah menyetujui, dengan ritme kirim yang aman dan pratinjau dry-run.<br/>
  Ringan, mengutamakan consent, dan bisa dilanjutkan setelah terputus.</b></p>

  <a href="https://github.com/nekonaru/spasms/releases"><img src="https://img.shields.io/github/v/release/nekonaru/spasms?style=flat-square&color=blue" alt="Release" /></a>
  <a href="https://github.com/nekonaru/spasms/actions/workflows/ci.yml"><img src="https://github.com/nekonaru/spasms/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Platform-Windows%20Linux%20Termux-555555?style=flat-square" alt="Platform" />
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License" />
  <img src="https://img.shields.io/badge/Status-Active-brightgreen?style=flat-square" alt="Status" />
</div>

<br />

[English](README.md) | **Bahasa Indonesia**

> [!NOTE]
> Kirim hanya ke nomor yang sudah menyetujui menerima pesan kamu. Selalu jalankan dengan `--dry-run` dulu untuk memeriksa jumlah penerima, lalu kirim dengan `--have-consent` dan file `--log`.

---

## Daftar Isi

- [Tentang](#tentang)
- [Fitur](#fitur)
- [Persyaratan](#persyaratan)
- [Instalasi](#instalasi)
- [Penggunaan](#penggunaan)
- [Konfigurasi](#konfigurasi)
- [Sumber Data](#sumber-data)
- [Struktur Project](#struktur-project)
- [Pengembangan](#pengembangan)
- [Pengujian](#pengujian)
- [Keamanan](#keamanan)
- [Continuous Integration](#continuous-integration)
- [FAQ](#faq)
- [Penulis](#penulis)
- [Penafian](#penafian)
- [Lisensi](#lisensi)

---

## Tentang

**Spasms** adalah tool command line kecil yang mengirim pesan WhatsApp melalui akun Fonnte milikmu sendiri. Tool ini mempertahankan mode satu nomor yang asli, dan menambahkan broadcast daftar kontak dengan normalisasi, deduplikasi, blocklist opt-out, ritme kirim yang aman, dan log hasil CSV yang bisa dilanjutkan. Cara menjalankannya sama di Windows, Linux, dan Android melalui Termux.

> _"Satu perintah untuk menjangkau kontak yang sudah menyetujui, dengan pratinjau sebelum apa pun terkirim."_

---

## Fitur

### Pengiriman Broadcast

| Fitur | Deskripsi |
|-------|-------------|
| **Broadcast daftar kontak** | Kirim satu pesan ke setiap nomor valid dalam file kontak CSV atau TXT |
| **Mode satu nomor** | Mode asli: ulangi satu pesan ke satu nomor dengan `--count` dan `--delay` |
| **Log hasil dan resume** | Setiap penerima yang selesai langsung ditulis ke log CSV, dan `--resume` melewati nomor yang sudah OK |
| **Template pesan** | Dengan `--template`, `{nama}` dan `{nomor}` diganti per penerima, memakai kolom nama di file kontakmu |
| **Ekspor kontak Termux** | `--export-termux-contacts` mengubah daftar kontak Android menjadi CSV kontak di Termux, untuk kamu periksa sebelum mengirim |

### Kontrol Campaign

| Fitur | Deskripsi |
|-------|-------------|
| **Variasi pesan** | Ulangi `-m` atau pakai `--message-file`, lalu pilih round-robin (default) atau acak per penerima |
| **Rate limit** | `--rate-limit N` membatasi kiriman per menit dengan merentangkan jeda antar penerima |
| **Jendela kirim** | `--window 09:00-17:00` menunggu di luar jendela, jendela lewat tengah malam seperti `22:00-06:00` juga bisa |
| **Beberapa file** | `--contacts` dan `--blocklist` bisa diulang dan digabung dengan deduplikasi antar file |
| **Nomor internasional** | `--intl` juga menerima nomor yang ditulis dengan kode negara lain |
| **Laporan campaign** | `--report FILE` menulis ringkasan JSON ter-mask berisi jumlah, durasi, dan kegagalan |
| **Ringkasan log** | `--status FILE` merangkum log yang ada dan menampilkan status terakhir per nomor |
| **File konfigurasi** | `--config spasms.json` menyuplai default untuk perintah panjang, dan flag CLI selalu menang |

### Kontrol Keamanan

| Fitur | Deskripsi |
|-------|-------------|
| **Pratinjau dry-run** | Menampilkan penerima yang sudah dinormalisasi dan dideduplikasi dengan nomor ter-mask, tanpa token dan tanpa panggilan jaringan |
| **Gerbang consent** | Pengiriman daftar kontak wajib memakai flag `--have-consent` |
| **Blocklist opt-out** | Nomor dalam file `--blocklist` dilewati dan dihitung sebelum pengiriman |
| **Ritme dan retry** | Pengiriman berurutan dengan `--delay`, opsi `--jitter`, dan retry `--max-attempts` yang dibatasi |
| **Batas input** | Nomor telepon, ukuran file, panjang pesan, dan rentang angka divalidasi sebelum pengiriman |

### Kompatibilitas

| Fitur | Deskripsi |
|-------|-------------|
| **Windows, Linux, dan Termux** | Kode dan perintah Python yang sama berjalan di desktop dan di Android melalui Termux |
| **File kontak toleran** | UTF-8 dengan atau tanpa BOM, baris LF atau CRLF, komentar, dan nomor duplikat ditangani |
| **Flag lama tetap ada** | `-n`, `-m`, `-c`, `-d`, dan `--nomor` dari script asli tetap bekerja |
| **Output layar ter-mask** | Nomor telepon di-mask di output terminal dan hanya tampil penuh di file log privat milikmu |

---

## Persyaratan

| Dependensi | Versi Minimum | Catatan |
|------------|---------------|---------|
| **Python** | 3.10 | Wajib ada di Windows, Linux, dan Termux |
| **requests** | 2.32 (`requirements.txt`) | Satu-satunya dependensi runtime, dipakai untuk panggilan API Fonnte |
| **Akun dan token Fonnte** | n/a | Disuplai lewat variabel lingkungan `FONTE_TOKEN`, lihat Konfigurasi |
| **Aplikasi Termux:API dan paket `termux-api`** | n/a | Opsional, hanya untuk `--export-termux-contacts` di Android |
| **Git** | Versi terbaru apa pun | Opsional, hanya diperlukan untuk clone atau update source |

> [!TIP]
> Kalau kamu hanya ingin menjalankan Spasms, kamu tidak perlu tool pengujian atau CI. Python, paket `requests`, dan token Fonnte sudah cukup. Script verifikasi hanya untuk pengembangan.

### Belum pernah memakai terminal? Mulai di sini

<details>
<summary><b>Cara membuka terminal di Windows</b></summary>

1. Tekan tombol **Windows**, ketik `PowerShell`, lalu tekan **Enter**
2. Jendela biru terbuka. Di situlah kamu mengetik perintah
3. Setiap perintah `python ...` atau `git ...` dalam panduan ini diketik di jendela itu, diikuti **Enter**

</details>

<details>
<summary><b>Cara membuka terminal di Linux</b></summary>

1. Tekan **Ctrl+Alt+T** di sebagian besar lingkungan desktop
2. Jendela terminal terbuka. Di situlah kamu mengetik perintah
3. Setiap perintah `python3 ...` atau `git ...` dalam panduan ini diketik di jendela itu, diikuti **Enter**

</details>

<details>
<summary><b>Cara memakai Termux di Android</b></summary>

1. Pasang aplikasi Termux (gunakan build terbaru dari GitHub atau F-Droid)
2. Buka Termux. Prompt yang tampil di aplikasi adalah terminal kamu
3. Setiap perintah `python3 ...` atau `pkg ...` dalam panduan ini diketik di sana, diikuti **Enter**

</details>

---

## Instalasi

### Opsi A: Pasang dari PyPI (paling mudah)

```bash
python -m pip install spasms
spasms --version
```

Sama caranya di Windows, Linux, dan Termux.

> [!IMPORTANT]
> Setel token Fonnte kamu sebagai variabel lingkungan (lihat Konfigurasi). Jangan pernah menempel token asli ke file, commit, atau chat.

### Opsi B: Unduh ZIP

1. Buka [halaman repository](https://github.com/nekonaru/spasms) di GitHub
2. Klik tombol hijau **Code**, pilih **Download ZIP**, lalu ekstrak ke folder pilihanmu
3. Buka terminal di folder hasil ekstrak dan pasang satu dependensi:

```bash
python -m pip install -r requirements.txt
```

### Opsi C: Jalankan dari source (untuk development / membaca atau mengubah kode)

#### 1. Ambil kode project

<details>
<summary><b>Saya sudah memasang Git</b></summary>

```bash
git clone https://github.com/nekonaru/spasms.git
cd spasms
```

</details>

<details>
<summary><b>Saya belum memasang Git</b></summary>

1. Buka halaman repository di GitHub
2. Klik tombol hijau **Code**, pilih **Download ZIP**
3. Ekstrak ZIP ke folder pilihanmu
4. Di terminal, masuk ke folder hasil ekstrak, misalnya:

```bash
cd Downloads/spasms-main
```

</details>

#### 2. Pasang dependensi dan verifikasi

Di Windows dan Linux:

```bash
python -m pip install -r requirements.txt
python scripts/verify.py
```

Di Android melalui Termux:

```bash
pkg update && pkg upgrade -y
pkg install -y python git
cd spasms
python3 -m pip install -r requirements.txt
python3 scripts/verify.py
```

> [!IMPORTANT]
> `scripts/verify.py` harus mencetak **VERIFY: PASS** sebelum kamu mengirim apa pun. Di Windows, gunakan `python` di tempat perintah di atas menulis `python3`.

#### 3. Uji jalankan kode

```bash
python3 spam_sms.py --help
python3 spam_sms.py -n 081234567890 --dry-run
```

---

## Penggunaan

### Peluncuran pertama

1. Salin `examples/contacts.example.csv` menjadi `contacts.csv` dan ganti nomor dummy dengan kontak yang sudah menyetujui
2. Setel token Fonnte kamu di lingkungan (lihat Konfigurasi)
3. Pratinjau campaign dengan `--dry-run` dan periksa jumlah penerima, duplikat yang dilewati, dan nomor yang terblokir
4. Kirim sungguhan dengan `--have-consent` dan file `--log`, supaya run bisa dilanjutkan bila berhenti

> [!NOTE]
> Percobaan ulang (retry) bisa mengirim pesan dua kali bila request timeout setelah Fonnte menerimanya. Jaga `--max-attempts` tetap 1 kecuali kamu menerima risiko itu.

### Penggunaan sehari-hari

- **Broadcast ke daftar kontak:** `python3 spam_sms.py --contacts contacts.csv --have-consent -m "Halo" -d 2 --log hasil.csv`
- **Melanjutkan broadcast yang terputus:** tambahkan `--resume` pada perintah yang sama dengan file `--log` yang sama
- **Uji pada subset kecil dulu:** tambahkan `--limit 10` untuk kirim hanya ke 10 penerima pertama
- **Lewati nomor opt-out:** tambahkan `--blocklist blocklist.txt` (format CSV atau TXT sama seperti kontak)
- **Personalisasi tiap pesan:** tambahkan `--template` dan pakai `{nama}` atau `{nomor}` di `-m`, misalnya `-m "Halo {nama}, jadwal kamu besok jam 9" --template`
- **Mulai dari kontak HP (Termux):** `python3 spam_sms.py --export-termux-contacts kontak.csv`, periksa file itu, lalu pakai dengan `--contacts`
- **Variasikan kalimat:** `-m "Pagi" -m "Siang"` bergantian, atau `--message-file pesan.txt --variant-mode random`
- **Atur untuk campaign panjang:** tambahkan `--rate-limit 20 --window 09:00-17:00 --report laporan.json`
- **Periksa log lama:** `python3 spam_sms.py --status hasil.csv`
- **Mode satu nomor asli:** `python3 spam_sms.py -n 081234567890 -m "halo" -c 5 -d 3`

Kode keluar: `0` berarti semua penerima berhasil, `2` berarti campaign berjalan tetapi setidaknya satu penerima gagal, `1` berarti error konfigurasi atau preflight menghentikan run sebelum pengiriman, dan `130` berarti kamu menghentikan run dengan Ctrl+C.

---

## Konfigurasi

| Variabel | Wajib | Catatan |
|----------|-------|---------|
| `FONTE_TOKEN` | Ya, untuk mengirim | Token API Fonnte kamu dari dashboard Fonnte. Tidak dibutuhkan untuk `--dry-run` |
| `FONNTE_TOKEN` | Tidak | Diterima sebagai alias bila `FONTE_TOKEN` kosong |

Di Windows PowerShell:

```powershell
$env:FONTE_TOKEN = "your-token"
```

Di Linux dan di Termux:

```bash
export FONTE_TOKEN="your-token"
```

> [!NOTE]
> Token yang disetel dengan cara ini hanya berlaku untuk sesi terminal saat ini. Buka terminal baru dan setel lagi. Nomor yang tampak salah ditolak pada preflight: nomor mobile Indonesia diterima dalam bentuk nasional (`08...`), polos (`8...`), atau internasional (`62...`, `+62...`), dan huruf atau catatan di dalam field nomor ditolak, bukan digabungkan ke nomor. Dengan `--intl`, nomor yang ditulis dengan kode negara lain (misalnya `+44...`) juga diterima.

Batas input menjaga file yang salah tidak membuat tool macet: file kontak maksimal 10 MB, 20.000 baris, 4.096 karakter per baris, dan 10.000 nomor, plus pesan maksimal 10.000 karakter.

### File konfigurasi

Berikan `--config spasms.json` agar tidak mengetik flag panjang berulang. Flag CLI selalu menang atas nilai di file. Consent, dry-run, resume, dan aksi mandiri tidak pernah dibaca dari file.

```json
{
  "contacts": ["contacts.csv"],
  "blocklist": ["blocklist.txt"],
  "template": true,
  "delay": 3,
  "rate_limit": 20,
  "window": "09:00-17:00",
  "log": "hasil.csv"
}
```

---

## Sumber Data

Spasms hanya mengirim pesan melalui akun Fonnte milikmu sendiri:

| Tujuan | Sumber |
|--------|--------|
| Pengiriman pesan | API Fonnte di `https://api.fonnte.com/send` |

> [!NOTE]
> Setiap pengiriman memakai device dan quota Fonnte kamu sesuai ketentuan akun Fonntemu. Periksa jumlah penerima di output `--dry-run` sebelum broadcast besar.

---

## Struktur Project

```
spasms/
├── spam_sms.py                       # entry point CLI, mode tunggal dan broadcast
├── broadcast/
│   ├── __init__.py                   # versi paket
│   ├── contacts.py                   # pemuatan kontak, normalisasi, blocklist
│   ├── fonnte.py                     # client API Fonnte dengan transport injectable
│   ├── sender.py                     # pengirim campaign berurutan dengan ritme
│   ├── report.py                     # log hasil CSV dan pemuatan resume
│   ├── templating.py                 # render {nama} dan {nomor} per penerima
│   ├── scheduler.py                  # parsing jendela kirim dan perhitungan tunggu
│   ├── termux.py                     # ekspor kontak Android melalui Termux
│   └── models.py                     # dataclass bersama
├── tests/                            # unit test, tanpa panggilan jaringan
├── scripts/
│   └── verify.py                     # byte-compile, test, dan pemindai dash
├── .githooks/
│   └── pre-commit                    # menjalankan scripts/verify.py sebelum commit
├── .github/
│   ├── workflows/
│   │   └── ci.yml                    # CI: test dengan coverage, audit dependensi
│   └── dependabot.yml                # alert update pip dan actions mingguan
├── examples/
│   ├── contacts.example.csv          # file kontak dummy untuk referensi format
│   ├── blocklist.example.txt         # file opt-out dummy untuk referensi format
│   └── config.example.json           # file konfigurasi dummy untuk referensi format
├── pyproject.toml
├── requirements.txt
├── LICENSE
├── README.md                         # dokumentasi utama (English)
└── README.id.md                      # dokumentasi (Bahasa Indonesia)
```

---

## Pengembangan

### Sebelum setiap push

1. Buat branch fitur dari `main`, misalnya `feat/perubahan-saya`
2. Jalankan `python3 scripts/verify.py` dan pastikan mencetak **VERIFY: PASS**
3. Commit dengan format `type: deskripsi singkat` (misalnya `feat: add retry backoff`), satu perubahan logis per commit
4. Push branch dan, untuk pull request, biarkan CI yang menilai hasilnya. Verifikasi push dengan `git log origin/<branch> --oneline -1`

### Menambah test

1. Buat atau perluas file di `tests/`, mengikuti penamaan `test_<area>.py` yang sudah ada
2. Palsukan jaringan: gunakan fake transport untuk client Fonnte atau fake client untuk CLI, jangan pernah panggilan API asli
3. Jalankan `python3 -m unittest discover -s tests -v` dan pastikan seluruh suite lulus

> [!WARNING]
> File kontak, file blocklist, dan log hasil berisi nomor telepon penuh. File tersebut sengaja diabaikan git. Jangan pernah meng-commit-nya, dan jangan mengedit output log hasil dengan tangan untuk memalsukan resume.

---

## Pengujian

Verifikasi sebelum setiap push. Ketiga pemeriksaan harus bersih:

```bash
python3 scripts/verify.py
python3 -m unittest discover -s tests -v
python3 spam_sms.py --help
```

| Pemeriksaan | Persyaratan |
|-------------|-------------|
| `python3 scripts/verify.py` | Harus mencetak **VERIFY: PASS** (byte-compile bersih, test lulus, tanpa em dash atau en dash) |
| `python3 -m unittest discover -s tests -v` | Harus meluluskan seluruh suite (150 test, tanpa panggilan jaringan eksternal) |
| `python3 spam_sms.py --help` | Harus mencetak usage dan keluar dengan bersih, ini smoke test-nya |

Konfigurasi lint: byte-compilation melalui `scripts/verify.py` adalah pemeriksaan sintaks yang ditegakkan. Tidak ada linter terpisah yang dipatok di repository ini.

---

## Keamanan

Spasms hanya membaca token Fonnte dari variabel lingkungan dan tidak pernah mencetaknya atau menulisnya ke log hasil. File yang cocok dengan `contacts*.csv`, `blocklist*.txt`, `hasil*.csv`, `results*.csv`, `*-log.csv`, dan `*.log` diabaikan git karena berisi nomor telepon, jadi jaga juga file data lain tetap privat. Di POSIX log hasil dibuat dengan izin hanya untuk pemilik (0600). Pengiriman memakai HTTPS melalui `requests` dengan verifikasi TLS tetap aktif, timeout di setiap request, rentang angka yang divalidasi, dan tanpa shell command yang dibangun dari input. Dependensi diaudit di CI, dan Dependabot membuka pull request update setiap minggu.

> [!NOTE]
> Untuk melaporkan kerentanan secara privat, ikuti jalur di [`SECURITY.md`](SECURITY.md). Jangan membuka issue publik yang berisi token atau nomor telepon.

---

## Continuous Integration

| Workflow | Tujuan |
|----------|--------|
| `ci.yml` | Byte-compile dan pemindaian dash, suite test dengan coverage (minimal 80%) di Python 3.10 sampai 3.13, dan audit dependensi `pip-audit` |
| `publish.yml` | Publish manual ke PyPI dengan trusted publishing, hanya jalan setelah setup PyPI sekali jadi |

Dependabot memeriksa `requirements.txt` dan GitHub Actions untuk update setiap minggu.

---

## FAQ

<details>
<summary><b>Kepada siapa saya boleh mengirim?</b></summary>

Hanya nomor yang milikmu sendiri atau yang sudah menyetujui menerima pesanmu. Mode daftar kontak menegakkannya dengan flag `--have-consent`, dan `--blocklist` membuat penerima bisa opt-out. Tool tidak bisa memverifikasi consent di dunia nyata, jadi tanggung jawabnya tetap padamu.

</details>

<details>
<summary><b>Kenapa daftar kontak wajib --have-consent tetapi mode tunggal tidak?</b></summary>

Mode satu nomor adalah perilaku asli, dibuat untuk nomor milikmu sendiri atau satu penerima yang menyetujui. Daftar berarti campaign, jadi pengiriman wajib memakai flag konfirmasi eksplisit darimu plus kebiasaan pratinjau `--dry-run`.

</details>

<details>
<summary><b>Apa yang terjadi bila sesi Termux berhenti di tengah broadcast?</b></summary>

Setiap penerima yang selesai sudah tertulis di file `--log`. Sambungkan ulang, setel token lagi, dan jalankan ulang perintah yang sama dengan `--resume`. Untuk run panjang kamu bisa opsional memasang `termux-api` plus aplikasi Termux:API lalu menjalankan `termux-wake-lock` sebelum mengirim, dan `termux-wake-unlock` setelah selesai.

</details>

<details>
<summary><b>Bisakah retry mengirim pesan yang sama dua kali?</b></summary>

Bisa. Bila request timeout setelah Fonnte menerimanya, hasilnya tidak diketahui dan retry bisa menggandakan pesan. Default `--max-attempts 1` menghindari ini. Naikkan hanya bila duplikat bisa diterima.

</details>

<details>
<summary><b>Bagaimana cara mempersonalisasi tiap pesan?</b></summary>

Tambahkan `--template` dan tulis `{nama}` atau `{nomor}` di pesanmu. Nama diambil dari kolom `nama` atau `name` di CSV kontakmu; tanpa nama, `{nama}` menjadi kosong. Pratinjau menampilkan contoh yang sudah dirender dengan nomor ter-mask.

</details>

<details>
<summary><b>Kenapa sebagian nomor ditolak?</b></summary>

Hanya nomor mobile Indonesia yang diterima, setelah normalisasi dari bentuk `08...`, `8...`, `62...`, atau `+62...`. Telepon rumah dan nomor asing ditolak pada preflight dengan nomor barisnya, sebelum apa pun terkirim.

</details>

<details>
<summary><b>Token saya bekerja di Windows tetapi tidak di Termux. Kenapa?</b></summary>

Setiap terminal punya lingkungannya sendiri. PowerShell memakai `$env:FONTE_TOKEN = "..."`, sedangkan Linux dan Termux memakai `export FONTE_TOKEN="..."`, dan nilai itu hanya berlaku untuk sesi tersebut.

</details>

---

## Penulis

<div align="center">

| [![Nicolas Dwi Dharma](https://github.com/nekonaru.png?size=100)](https://github.com/nekonaru) |
|:---:|
| **Nicolas Dwi Dharma** |
| [github.com/nekonaru](https://github.com/nekonaru) |

</div>

---

## Penafian

Spasms adalah project open source independen dan tidak berafiliasi dengan, tidak didukung oleh, dan tidak disponsori oleh Fonnte, WhatsApp, atau Meta. Kamu bertanggung jawab atas consent, isi pesan, dan kepatuhan pada hukum yang berlaku serta ketentuan Fonnte dan WhatsApp. Setiap pengiriman memakai akun dan quota Fonnte milikmu sendiri.

---

## Lisensi

Didistribusikan di bawah **Lisensi MIT**. Lihat [`LICENSE`](LICENSE) untuk informasi lebih lanjut.
