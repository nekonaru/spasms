# Changelog

## v0.3.1

Rilis privasi dan test: izin log hanya untuk pemilik dan test transport HTTP asli.

## Perbaikan bug

- **File log hanya untuk pemilik.** Di POSIX log hasil di-set ke mode 0600 karena berisi nomor telepon, sehingga user lain di mesin yang sama tidak bisa membacanya.

## Peningkatan

- **Test integrasi transport.** Transport requests yang asli kini diuji terhadap server HTTP lokal, memverifikasi header Authorization, encoding form, dan parsing respons tanpa mock.
- **Terbit di PyPI.** Pasang dengan `pip install spasms`, sudah diverifikasi di lingkungan bersih.

## v0.3.0

Rilis file konfigurasi: default yang bisa dipakai ulang untuk perintah panjang, plus pass coverage yang meninggalkan suite di 147 test.

## Fitur baru

- **File konfigurasi.** `--config spasms.json` menyuplai default untuk contacts, blocklist, pesan, template, nomor internasional, delay, jitter, rate limit, window, retry, timeout, log, limit, dan mode variasi.
- **Flag CLI selalu menang.** Nilai yang diberikan di command line menimpa isi file, dan key yang tidak dikenal ditolak dengan error yang jelas.
- **Consent bukan key konfigurasi.** `--have-consent`, dry-run, resume, dan aksi mandiri tidak bisa diatur dari file, jadi consent tetap keputusan per run.

## Peningkatan

- **Coverage 98 persen.** Cabang error CLI yang tersisa, jalur ekspor Termux, ringkasan status, dan batas limit kini punya test.
- **Kode mati dihapus.** Helper ukuran file yang tidak terpakai dihapus.

## v0.2.1

Rilis hardening: respons API lebih kokoh, penjaga dash lebih luas, dan suite test lebih besar.

## Peningkatan

- **Error HTTP sementara di-retry.** Respons 408, 425, dan 429 di-retry seperti 5xx, dan respons 2xx apa pun dengan `status: true` dihitung sukses.
- **Penanganan respons defensif.** Body respons yang hilang atau teks yang tidak terbaca dari API gagal dengan aman, bukan crash.
- **Penjaga dash lebih luas.** Script verifikasi kini memindai setiap file teks UTF-8, termasuk yang tanpa ekstensi seperti `LICENSE`.
- **Suite test lebih besar.** Suite bertambah dari 113 ke 128 test, mencakup jalur error CLI, alias, retry habis, batas input, dan flush log.

## v0.2.0

Rilis campaign toolkit: nomor internasional, beberapa file kontak, variasi pesan, rate limit, jendela kirim, laporan JSON, dan ringkasan log.

## Fitur baru

- **Nomor internasional.** `--intl` juga menerima nomor yang ditulis dengan kode negara lain, sementara nomor Indonesia tetap dinormalisasi seperti sebelumnya.
- **Beberapa file kontak dan blocklist.** `--contacts` dan `--blocklist` bisa diulang dan digabung dengan deduplikasi antar file.
- **Variasi pesan.** Ulangi `-m` atau pakai `--message-file`, dan tiap penerima mendapat variasi berikutnya secara round-robin, atau acak dengan `--variant-mode random`.
- **Rate limit dan jendela kirim.** `--rate-limit N` membatasi kiriman per menit, dan `--window HH:MM-HH:MM` menunggu di luar jendela, termasuk jendela lewat tengah malam.
- **Laporan campaign.** `--report FILE` menulis ringkasan JSON ter-mask berisi jumlah, durasi, dan kegagalan, aman untuk dibagikan.
- **Ringkasan log.** `--status FILE` merangkum log hasil yang ada dan menampilkan status terakhir per nomor.
- **Dukungan Retry-After.** Bila API meminta melambat, retry menunggu sesuai permintaannya (dibatasi satu jam).

## Peningkatan

- **Log bertimestamp.** Setiap baris hasil membawa timestamp ISO, dan log lama tetap bisa di-resume karena kolom dibaca berdasarkan nama.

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
