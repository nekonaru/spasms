# Changelog

## v0.1.0

Rilis broadcast CLI pertama: pengiriman daftar kontak melalui Fonnte dengan pratinjau dry-run, gerbang consent, blocklist opt-out, log hasil yang bisa dilanjutkan, serta dukungan Windows, Linux, dan Termux.

## Fitur baru

- **Broadcast daftar kontak.** Kirim satu pesan ke setiap nomor valid dalam file CSV atau TXT, dengan normalisasi ke bentuk internasional, deduplikasi, dan laporan preflight untuk baris tidak valid.
- **Pratinjau dry-run.** Pratinjau penerima, duplikat yang dilewati, dan nomor yang terblokir tanpa token dan tanpa panggilan jaringan.
- **Kontrol consent dan opt-out.** Pengiriman daftar kontak wajib memakai `--have-consent`, dan `--blocklist` melewati nomor opt-out. Nomor di-mask di output terminal.
- **Log hasil yang bisa dilanjutkan.** Setiap penerima yang selesai langsung ditulis ke log CSV, dan `--resume` melanjutkan campaign yang terputus.
- **Ritme dan retry terbatas.** Pengiriman berurutan dengan `--delay`, opsi `--jitter`, dan retry `--max-attempts` untuk kegagalan yang bisa diulang.
- **Template pesan.** `--template` mengganti `{nama}` dan `{nomor}` per penerima, memakai kolom nama di file kontak.
- **Ekspor kontak Termux.** `--export-termux-contacts` menulis daftar kontak Android sebagai CSV kontak di Termux, untuk diperiksa sebelum mengirim.

## Peningkatan

- **Engine modular.** Script tunggal kini menjadi CLI tipis di atas paket `broadcast` yang teruji, dengan transport Fonnte yang bisa diinjeksi untuk test offline.
- **Kompatibilitas lama penuh.** Mode satu nomor mempertahankan `-n`, `-m`, `-c`, `-d`, dan alias `--nomor`.
- **Pipeline pengiriman terverifikasi.** Script verifikasi lokal, pre-commit hook, matriks test CI dengan coverage, audit dependensi, dan alert Dependabot mingguan menjaga setiap push.
- **Parsing input diperketat.** Kolom nomor ditemukan lewat nama header di file koma, titik koma, atau tab, nomor bercatatan ditolak alih-alih digabung ke penerima yang salah, dan batas ukuran file, baris, serta jumlah ditegakkan.

## Perbaikan bug

- **Penanganan respons lebih aman.** Respons Fonnte yang non-JSON dan respons error diklasifikasikan dengan bersih, bukan crash atau salah hitung, dan teks token atau karakter kontrol terminal di detail API dibersihkan.
- **Integritas log.** Campaign baru memotong log alih-alih menambahkan header kedua, dan append memperbaiki newline akhir yang hilang, sehingga resume tidak pernah melewati atau mengulang penerima karena kecelakaan.
- **Kode keluar bersih.** Error pemakaian argumen keluar dengan kode 1 seperti error konfigurasi lain, path log yang tidak terbaca gagal dengan pesan jelas, dan kode 2 hanya berarti pengiriman sebagian.

## Perubahan breaking

- **Kode keluar.** Run kini mengembalikan `0` hanya bila semua penerima berhasil, `2` untuk kegagalan sebagian, `1` untuk error konfigurasi atau preflight, dan `130` bila dihentikan di tengah. Migrasikan script yang memperlakukan keberhasilan sebagian sebagai exit `0`.
- **Pesan default mode tunggal.** Pesan bawaan kini berbahasa Inggris. Berikan `-m` secara eksplisit untuk mempertahankan redaksi khusus.
