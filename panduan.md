# Proyek Akhir Administrasi Server: Infrastruktur IT Klinik Sehat Sentosa

Kelompok 01 · Administrasi Server (Pertemuan 13) · S1 Informatika, UPN Veteran Yogyakarta

README ini menjelaskan **konsep proyek** supaya semua anggota paham gambaran besarnya, bukan hanya bagiannya sendiri. Semua anggota bisa ditanya tentang seluruh sistem saat Q&A.

> **Catatan:** nama klinik hanya contoh, dan semua data pasien adalah **data dummy**.

---

## 1. Cerita singkat proyek

Klinik Sehat Sentosa adalah klinik pratama yang butuh server terpusat untuk:

- pendaftaran pasien,
- data kunjungan,
- dokumen administrasi.

Data pasien bersifat sensitif, jadi yang diutamakan adalah:

1. **Keamanan:** hardening ketat (Azure NSG + UFW, SSH key-only, Fail2ban, isolasi hak akses sudo & immutable config), user database berhak minimal, akses dibatasi.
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

Kelompok 01 mengimplementasikan arsitektur **Single-Node Cloud VPS** pada **Microsoft Azure** (Ubuntu Server 24.04 LTS) dengan zona DNS `kel01.lab`. Seluruh layanan dikonsolidasikan pada satu instance server yang dapat diakses bersama oleh tim melalui jaringan internet publik dan tunnel/resolver.

| Hostname | IP Privat | IP Publik | Layanan | Subdomain DNS (`kel01.lab`) |
|---|---|---|---|---|
| `srv-klinik-kel01` | `172.16.0.4` | `20.211.80.67` | BIND9 (DNS), Nginx HTTPS (Portal), PostgreSQL, Samba, Prometheus + Grafana, Backup | `kel01.lab`, `www`, `db`, `mon` |

```
                       Pengguna & Admin Klinik
                       /          |          \
               HTTPS 443      Samba 445    Grafana 3000
                     /            |            \
        +--------------------------------------------------+
        |         srv-klinik-kel01 (Azure VPS)             |
        |         IP: 20.211.80.67 / 172.16.0.4            |
        |                                                  |
        |  [BIND9 DNS] ---> [Nginx HTTPS :443]             |
        |                          |                       |
        |                          v (127.0.0.1:5432)      |
        |                   [PostgreSQL DB]                |
        |                          |                       |
        |      [Samba :445]        v (pg_dump / tar)       |
        |            +-----> [Backup Storage]              |
        |                                                  |
        |  [node_exporter] ---> [Prometheus] ---> [Grafana]|
        +--------------------------------------------------+
```

Aturan akses dan isolasi keamanan yang diterapkan:

- Pengguna membuka portal lewat **HTTPS (443)** dan dokumen lewat **Samba (445)**.
- **PostgreSQL (`app_klinik`) hanya menerima koneksi lokal (`127.0.0.1`) dari layanan aplikasi/portal.** Akses langsung dari luar VPS ditolak oleh `pg_hba.conf`, UFW, dan Azure Network Security Group (NSG).
- Samba hanya mengizinkan akses sesuai hak per grup divisi (`administrasi` dan `medis`).
- Prometheus & `node_exporter` memantau metrik kesehatan sistem dan menyimpan salinan backup terenkripsi/terkompresi.

### Alur sebuah permintaan

1. Pengguna mengakses `https://kel01.lab` (melalui DNS BIND9 `kel01.lab` atau pemetaan `hosts` klien).
2. **Nginx** menerima koneksi di port 80/443, mengalihkan HTTP ke HTTPS (sertifikat *self-signed* TLS 1.2/1.3), dan menyajikan portal pendaftaran.
3. Portal menyimpan atau membaca data pasien dummy dari **PostgreSQL** (`app_klinik`) secara lokal di `srv-klinik-kel01`.

Urutan ketergantungannya: **Fondasi VM & Akses Tim → DNS → Web HTTPS → Database & Samba → Hardening → Monitoring & Backup → Automasi**.

---

## 3. Pembagian peran

| No | Peran | Tanggung jawab | Tahap | Anggota |
|---|---|---|---|---|
| 1 | Jaringan dan web | Fondasi VPS, BIND9 (zona `kel01.lab`), Nginx HTTPS, portal pendaftaran dummy | 0, 1, 3 | **Dimas** *(take over)* |
| 2 | Data | PostgreSQL (user `app_klinik`, `pg_hba.conf`), Samba dengan hak per grup | 2, 4 | **Alya** |
| 3 | Keamanan dan automasi | UFW, SSH kunci, fail2ban, playbook Ansible atau skrip shell idempoten | 5, 8 | **Zaky** |
| 4 | Monitoring dan backup | node_exporter, Prometheus, Grafana, alert, skrip backup, uji restore, RPO/RTO | 6, 7 | **Dimas** |
| 5 | Dokumentasi dan QA | Diagram, inventaris, runbook, change log, kumpulan bukti, latihan demo | 9 + semua | **Anjani** |

*(Catatan: Porsi Peran 1 dialihkan ke Dimas sehingga pengerjaan Fondasi VPS, DNS, Web HTTPS, Monitoring, dan Backup terintegrasi secara berurutan).*

---

## 4. Tahapan pengerjaan

Prinsipnya: **satu lapisan per tahap, uji, lalu buat snapshot Azure Disk sebelum lanjut.** Kalau ada error atau konfigurasi rusak, lakukan *restore* disk dari snapshot terakhir.

| Tahap | Target | Hasil | Snapshot Azure |
|---|---|---|---|
| 0. VM dasar | `srv-klinik-kel01` | VPS aktif, akun user tim + SSH key, grup `klinik-team`, pembatasan `sudoers` | `S0-base` |
| 1. DNS BIND9 | `srv-klinik-kel01` | Zona `kel01.lab` (`www`, `db`, `mon`) ter-resolve | `S1-dns-ok` |
| 2. PostgreSQL | `srv-klinik-kel01` | Database `app_klinik` aktif, hanya menerima koneksi lokal dari portal | `S2-db-ok` |
| 3. Web Nginx HTTPS | `srv-klinik-kel01` | HTTPS aktif (`S3a-https`) & portal tersambung ke PostgreSQL (`S3b-app`) | `S3a-https`, `S3b-app` |
| 4. Samba | `srv-klinik-kel01` | Share dokumen klinik dengan hak akses per grup | `S4-samba-ok` |
| 5. Hardening | `srv-klinik-kel01` | UFW, SSH key-only, Fail2ban terbukti memblokir akses ilegal | `S5-hardened` |
| 6. Monitoring | `srv-klinik-kel01` | Dashboard Prometheus + Grafana dan alert menyala | `S6-monitoring` |
| 7. Backup dan restore | `srv-klinik-kel01` | Backup harian DB & Samba otomatis, uji restore berhasil | `S7-backup` |
| 8. Automasi | `srv-klinik-kel01` | Playbook Ansible / skrip idempoten teruji | `S8-automasi` |
| 9. Dokumentasi dan latihan | Semua | Runbook lengkap, bukti pengujian, latihan demo penuh | - |

### Kebiasaan kerja di semua tahap

- **Satu perubahan, satu uji.** Jangan menumpuk beberapa konfigurasi sebelum menguji.
- **Cek sintaks sebelum reload:** `named-checkconf`, `nginx -t`, `sshd -t`, `visudo -c`, `testparm`.
- **Proteksi konfigurasi inti:** File produksi penting dilindungi atribut `chattr +i` agar tidak tertimpa secara tidak sengaja saat anggota lain bekerja paralel.
- **Saat gagal, lihat log:** `journalctl -u <layanan> -n 50 --no-pager`.
- **Catat semua perintah yang berhasil ke runbook** dan salin file konfigurasi ke repositori GitHub.

---

## 5. Cara kerja tim secara kolaboratif di VPS

Seluruh anggota bekerja pada **satu VPS Cloud yang sama (`20.211.80.67`)** dengan akun Linux masing-masing (`dimas`, `alya`, `zaky`, `anjani`, `fahmi`), lalu menyinkronkan file konfigurasi dan bukti ke **GitHub**.

### Isolasi & Ruang Kerja di VPS

- **Akses SSH:** Setiap anggota login menggunakan pasangan SSH Key masing-masing (`ssh -i <private_key> <username>@20.211.80.67`).
- **Direktori Kolaborasi (`/opt/klinik/`):** Berizin `2775` (SGID grup `klinik-team`) yang terbagi per area kerja (`web/`, `data-storage/`, `hardening-automasi/`, `monitoring-backup/`) sehingga file tidak saling tumpang tindih.
- **Pembatasan `sudoers`:** Anggota dapat menjalankan instalasi paket dan konfigurasi layanan, namun dibatasi dari perintah destruktif sistem (`deluser`, `shutdown`, `reboot`, `chattr`, `visudo`).

### Alur Kerja Git & Transfer File

```bash
# 1. Tarik file konfigurasi/bukti dari VPS ke laptop (jalankan di laptop)
scp -i <path_private_key> -r <user>@20.211.80.67:/opt/klinik/<folder>/ .

# 2. Simpan ke repo lokal dan push ke GitHub
git pull
git checkout -b <nama-fitur>
git add .
git commit -m "docs(tahapX): tambah konfigurasi dan bukti pengujian"
git push -u origin <nama-fitur>
```

Aturan Git:

- Satu orang mengerjakan satu folder bagian, supaya tidak ada konflik pengeditan file.
- Perbaikan yang dilakukan langsung di VPS wajib disalin ke repo agar dokumentasi selalu sinkron dengan server produksi.
- **Dilarang keras commit private key SSH (`.pem`/`.key`), sertifikat private key SSL (`kel01.lab.key`), password, atau file `.env`.**

---

## 6. Struktur repositori

```
proyek-klinik/
├── README.md
├── .gitignore
├── 0-baseline-srv/          # Konfigurasi Netplan aktif VPS Azure (50-cloud-init.yaml)
├── 1-jaringan-web/          # dns/ (BIND9), nginx/ (vhost & info SSL), portal/
├── 2-data/                  # postgres/ (skema & pg_hba), samba/ (smb.conf)
├── 3-keamanan-automasi/     # ufw/, ssh/, fail2ban/, ansible/
├── 4-monitoring-backup/     # node-exporter/, prometheus-grafana/, backup/
└── docs/                    # diagram/, inventaris, runbook, change log, bukti/tahap0..9
```

---

## 7. Hasil akhir yang dikumpulkan

1. **Arsitektur:** Cloud VPS terpadu dengan 4 layanan inti (DNS, web portal HTTPS, database pasien, file sharing).
2. **Hardening:** Azure NSG + UFW default deny, SSH hanya kunci, Fail2ban, hak akses Samba per divisi, serta isolasi hak akses admin tim.
3. **Monitoring:** Prometheus + Grafana + Alertmanager untuk metrik VPS (alert disk > 80% dan CPU > 90% berkelanjutan).
4. **Backup:** Skrip harian otomatis (`cron`) untuk dump PostgreSQL dan arsip folder Samba, disertai rencana DR (usulan RPO 24 jam, RTO 1 jam).
5. **Automasi:** Playbook Ansible atau skrip shell untuk hardening dasar dan `node_exporter` (dijalankan dua kali, hasil kedua idempoten / `changed=0`).
6. **Dokumentasi:** Laporan teknis, diagram arsitektur, inventaris, runbook, rencana backup & DR, serta change log.
7. **Presentasi:** 15 menit + tanya jawab. **Semua layanan harus hidup dan didemonstrasikan langsung di VPS saat presentasi.**

### Bukti yang akan ditunjukkan saat demo

| Area | Bukti |
|---|---|
| DNS | `dig @20.211.80.67 kel01.lab` dan resolusi subdomain (`db`, `mon`) |
| Web | Akses `https://kel01.lab`, input pasien dummy, data tersimpan |
| Database | Data muncul di PostgreSQL `app_klinik`; koneksi langsung dari IP luar ditolak |
| File sharing | Akses share Samba dari klien; user tanpa hak divisi ditolak |
| Hardening | `ufw status verbose`, login SSH tanpa key ditolak, IP terblokir Fail2ban |
| Monitoring | Dashboard Grafana aktif; simulasi alert menyala saat threshold tercapai |
| Backup dan DR | Uji restore database & file dari hasil backup berhasil, durasi RTO dicatat |
| Automasi | Jalankan playbook/skrip dua kali, eksekusi kedua menunjukkan `changed=0` |

---

## 8. Aturan kerja tim

1. **Uji silang keamanan:** Hardening (Tahap 5) diuji oleh anggota lain selain pembuatnya.
2. **Validasi per tahap:** Peran 5 (Anjani) memverifikasi bukti pengujian dan nama snapshot Azure di setiap akhir tahap sebelum lanjut ke tahap berikutnya.
3. **Penguasaan menyeluruh:** Setiap anggota memahami alur keseluruhan sistem dan siap mendemonstrasikan layanan milik anggota lain saat sesi Q&A.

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