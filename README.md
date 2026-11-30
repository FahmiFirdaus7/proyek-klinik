# Proyek Akhir Administrasi Server: Infrastruktur IT Klinik Sehat Sentosa

Kelompok 01 · Administrasi Server (Pertemuan 13) · S1 Informatika, UPN Veteran Yogyakarta

README ini menjelaskan **konsep proyek** supaya semua anggota paham gambaran besarnya, bukan hanya bagiannya sendiri. Semua anggota bisa ditanya tentang seluruh sistem saat Q&A.

> **Catatan:** nama klinik hanya contoh, dan semua data pasien adalah **data dummy**.

---

## 1. Cerita singkat proyek

Klinik Sehat Sentosa adalah klinik pratama yang butuh server internal untuk:

- pendaftaran pasien,
- data kunjungan,
- dokumen administrasi.

Data pasien bersifat sensitif, jadi yang diutamakan adalah:

1. **Keamanan:** hardening ketat, user database berhak minimal, akses dibatasi.
2. **Ketersediaan:** layanan harus hidup di jam kerja klinik, sehingga backup, RPO, dan RTO punya alasan nyata.

Siapa yang memakai sistem ini:

| Pengguna | Kebutuhan | Layanan |
|---|---|---|
| Staf pendaftaran | Input dan cari data pasien | Web portal + database |
| Dokter dan perawat | Lihat jadwal, catat kunjungan | Web portal + database |
| Keuangan dan apotek | Simpan laporan dan dokumen | File sharing (Samba) |
| Admin IT (kelompok kita) | Kelola dan pantau server | SSH, monitoring, backup |

---

## 2. Arsitektur

Ada **3 VM** (VirtualBox, Ubuntu Server 24.04 LTS) di jaringan host-only `192.168.56.0/24`, dengan zona DNS `kel01.lab`.

| VM | IP | Layanan | Nama DNS |
|---|---|---|---|
| `srv-web` | 192.168.56.11 | BIND9 (DNS) + Nginx HTTPS (portal pendaftaran) | `ns`, `daftar` |
| `srv-db` | 192.168.56.12 | PostgreSQL (data pasien dummy) + Samba (dokumen klinik) | `db`, `files` |
| `srv-mon` | 192.168.56.13 | Prometheus + Grafana + Alertmanager (Docker), tujuan salinan backup | `mon` |

```
                 Pengguna klinik
                 /             \
         HTTPS 443             Samba 445
               /                 \
        +-----------+  SQL 5432  +-----------+  backup  +-----------+
        |  srv-web  | ---------> |   srv-db  | -------> |  srv-mon  |
        |   .11     |            |    .12    |          |    .13    |
        | BIND9     |            | PostgreSQL|          | Prometheus|
        | Nginx     |            | Samba     |          | Grafana   |
        +-----------+            +-----------+          +-----------+
              ^                        ^                      |
              +---- node_exporter -----+----------------------+
                  (Prometheus mengambil metrik)
```

Aturan akses yang harus diingat:

- Pengguna membuka portal lewat **HTTPS** dan dokumen lewat **Samba**.
- **PostgreSQL hanya menerima koneksi dari `srv-web`.** Koneksi dari host lain harus ditolak.
- Samba hanya bisa diakses dari jaringan klinik, dengan hak per grup (`administrasi` dan `medis`).
- `srv-mon` memantau kedua VM lain dan menyimpan salinan backup.

### Alur sebuah permintaan

1. Pengguna mengetik `daftar.kel01.lab`.
2. **DNS (BIND9)** di `srv-web` mengubah nama itu menjadi `192.168.56.11`.
3. **Nginx** melayani halaman portal lewat HTTPS (sertifikat self-signed).
4. Portal menyimpan atau membaca data pasien dummy dari **PostgreSQL** di `srv-db` (`db.kel01.lab`).

Jadi urutan ketergantungannya: **DNS → web → database**. Karena itu DNS dikerjakan lebih dulu.

---

## 3. Pembagian peran

| No | Peran | Tanggung jawab | Tahap | Anggota |
|---|---|---|---|---|
| 1 | Jaringan dan web | BIND9 (zona `kel01.lab`), Nginx HTTPS, portal pendaftaran dummy | 0, 1, 3 | (isi nama) |
| 2 | Data | PostgreSQL (user `app_klinik`, `pg_hba.conf`), Samba dengan hak per grup | 2, 4 | (isi nama) |
| 3 | Keamanan dan automasi | UFW, SSH kunci, fail2ban, playbook Ansible atau skrip shell | 5, 8 | (isi nama) |
| 4 | Monitoring dan backup | node_exporter, Prometheus, Grafana, alert, skrip backup, uji restore, RPO/RTO | 6, 7 | (isi nama) |
| 5 | Dokumentasi dan QA | Diagram, inventaris, runbook, change log, kumpulan bukti, latihan demo | 9 + semua | (isi nama) |

Cadangan peran (supaya pekerjaan tidak berhenti kalau ada yang berhalangan): 1 mencadangi 2, 2 mencadangi 3, 3 mencadangi 4, 4 mencadangi 1. Peran 5 menjadi cadangan sisi dokumentasi untuk semua peran.

---

## 4. Tahapan pengerjaan

Prinsipnya: **satu lapisan per tahap, uji, lalu snapshot sebelum lanjut.** Kalau ada error, kembali ke snapshot terakhir, bukan ke awal.

| Tahap | VM | Hasil | Snapshot |
|---|---|---|---|
| 0. VM dasar | semua | 3 VM saling terhubung, SSH kunci jalan | `S0-base` |
| 1. DNS BIND9 | srv-web | Nama `kel01.lab` ter-resolve | `S1-dns-ok` |
| 2. PostgreSQL | srv-db | Database klinik hanya bisa diakses dari srv-web | `S2-db-ok` |
| 3. Web Nginx HTTPS | srv-web | Portal pendaftaran tersambung ke database | `S3a-https`, `S3b-app` |
| 4. Samba | srv-db | Share dokumen dengan hak per grup | `S4-samba-ok` |
| 5. Hardening | semua | UFW, SSH kunci, fail2ban terbukti | `S5-hardened` |
| 6. Monitoring | srv-mon | Dashboard dan alert menyala | `S6-monitoring` |
| 7. Backup dan restore | srv-db, srv-mon | Backup harian, restore teruji | `S7-backup` |
| 8. Automasi | semua | Playbook atau skrip idempoten | `S8-automasi` |
| 9. Dokumentasi dan latihan | semua | Runbook, bukti, demo penuh | - |

Jika waktu mepet, prioritasnya: **tahap 0-5**, lalu **7 (backup)**, lalu **6 (monitoring)**, lalu **8 (automasi)**. Backup dan monitoring butuh waktu untuk diuji, jadi jangan ditunda sampai akhir.

### Kebiasaan kerja di semua tahap

- Satu perubahan, satu uji. Jangan menumpuk beberapa konfigurasi sebelum menguji.
- Cek sintaks sebelum reload: `named-checkconf`, `nginx -t`, `sshd -t`, `testparm`.
- Backup file sebelum diedit: `cp file file.bak`.
- Saat gagal, lihat log: `journalctl -u <layanan> -n 50 --no-pager`.
- Catat semua perintah yang berhasil ke runbook. Isinya nanti jadi dokumentasi sekaligus bahan skrip automasi.

---

## 5. Cara kerja tim tanpa harus memakai VM atau laptop yang sama

Setiap anggota **punya salinan 3 VM sendiri** di laptopnya, lalu hasil kerja digabung lewat **Git**. Yang dibagikan adalah konfigurasi dan skrip, bukan mesinnya.

Hal yang perlu dipahami:

- Jaringan host-only VirtualBox bersifat **lokal per laptop**. Jadi semua anggota boleh memakai IP yang sama (`.11`, `.12`, `.13`) tanpa bentrok, dan konfigurasi bisa dipakai ulang tanpa diubah.
- **Tahap 0 dikerjakan bersama**: satu orang mengetik, yang lain mengamati, supaya semua punya fondasi dan tabel IP yang sama. Setelah itu tiap orang membuat VM dasar dengan langkah yang sama.
- Mana yang perlu VM dan mana yang tidak:

| Dikerjakan di laptop (tanpa VM) | Wajib diuji di VM |
|---|---|
| Git, README, laporan, slide | Konfigurasi layanan (BIND9, Nginx, PostgreSQL, Samba) |
| Diagram topologi dan rancangan IP | UFW, SSH, fail2ban |
| Menulis skrip dan file konfigurasi | Cron backup, restore, service Docker |
| Review kode teman lewat Pull Request | Screenshot bukti untuk laporan dan demo |

Alurnya: **tulis di laptop, uji di VM, ambil bukti dari VM, simpan hasilnya di repo.**

### Alur Git harian

```bash
git pull                              # ambil versi terbaru
git checkout -b dns-bind9             # branch per bagian
# kerjakan, uji di VM, simpan file konfigurasi ke folder repo
git add .
git commit -m "tambah zona kel01.lab"
git push -u origin dns-bind9          # lalu buat Pull Request ke main
```

Aturan Git:

- Satu orang mengerjakan satu bagian, supaya tidak ada dua orang mengedit file yang sama.
- Commit kecil dan sering, dengan pesan yang jelas.
- Perbaikan yang dilakukan langsung di VM harus dicatat ke repo, kalau tidak akan hilang.
- **Jangan commit password, kunci SSH, atau file `.env`.** Masukkan ke `.gitignore`. Kredensial juga tidak boleh ada di dokumentasi.

### Memindahkan file antara laptop dan VM

Pakai SSH (port forwarding VirtualBox), jalankan **dari laptop**, bukan dari dalam VM:

```bash
# kirim ke VM
scp -P <port-forward> file.conf user@127.0.0.1:/home/user/
# ambil dari VM
scp -P <port-forward> user@127.0.0.1:/home/user/file.conf .
```

Alternatif yang lebih praktis: **VS Code Remote-SSH**, sehingga file diedit langsung di VM dari laptop. Kalau skrip dari laptop Windows error dengan `\r: command not found`, ubah format barisnya dengan `dos2unix nama.sh`.

---

## 6. Struktur repositori

```
proyek-klinik/
├── README.md
├── .gitignore
├── docs/                    # diagram, inventaris, runbook, change log, bukti
├── 1-jaringan-web/          # dns/ (BIND9), nginx/, portal/
├── 2-data/                  # postgres/, samba/
├── 3-keamanan-automasi/     # ufw/, ssh/, fail2ban/, ansible/
└── 4-monitoring-backup/     # node-exporter/, prometheus-grafana/, backup/
```

---

## 7. Hasil akhir yang dikumpulkan

1. **Arsitektur:** 3 VM dengan 4 layanan (DNS, web portal HTTPS, database pasien, file sharing).
2. **Hardening:** UFW default deny, SSH hanya kunci, fail2ban, hak akses Samba per divisi.
3. **Monitoring:** Prometheus + Grafana + Alertmanager untuk ketiga VM (alert disk > 80% dan CPU > 90% berkelanjutan).
4. **Backup:** skrip harian untuk database dan folder Samba, plus rencana DR (usulan RPO 24 jam, RTO 1 jam).
5. **Automasi:** playbook Ansible atau skrip shell untuk hardening dasar dan node_exporter (jalan dua kali, hasil kedua `changed=0`).
6. **Dokumentasi:** laporan teknis, diagram, inventaris, runbook, rencana backup dan DR, change log.
7. **Presentasi:** 15 menit + tanya jawab. **Semua layanan harus hidup saat presentasi**, bukan hanya tangkapan layar.

### Bukti yang akan ditunjukkan saat demo

| Area | Bukti |
|---|---|
| DNS | `dig daftar.kel01.lab` dari VM lain |
| Web | Buka `https://daftar.kel01.lab`, input pasien dummy |
| Database | Data tampil di portal; koneksi dari host lain ditolak |
| File sharing | Akses dari klien; user tanpa hak ditolak |
| Hardening | `ufw status`, login password ditolak, IP terblokir fail2ban |
| Monitoring | Dashboard 3 VM; alert menyala saat disk atau CPU terpenuhi |
| Backup dan DR | Restore ke VM bersih berhasil, waktunya dicatat |
| Automasi | Jalankan dua kali, hasil kedua `changed=0` |

---

## 8. Aturan agar beban tetap merata

1. Setiap peran punya satu cadangan (lihat bagian 3).
2. Hardening (tahap 5) **diuji oleh orang lain**, bukan pembuatnya.
3. Peran 5 meminta bukti (hasil uji dan nama snapshot) di akhir tiap tahap sebelum tahap berikutnya dimulai.
4. Uji silang akhir: tiap anggota mendemonstrasikan layanan milik anggota lain.
5. Tiap VM memakai hostname dan IP sesuai tabel (`srv-web`, `srv-db`, `srv-mon`).

---

## 9. Penilaian (25% dari nilai akhir)

| Kode | Dimensi | Bobot |
|---|---|---|
| K1 | Rancangan arsitektur | 20% |
| K2 | Implementasi layanan | 20% |
| K3 | Keamanan dan hardening | 15% |
| K4 | Monitoring, backup, automasi | 15% |
| K5 | Dokumentasi teknis | 10% |
| K6 | Komunikasi dan presentasi | 10% |
| K7 | Kerja sama tim | 10% |

Pekan 16 adalah EAS, jadi proyek harus selesai sebelum itu.
