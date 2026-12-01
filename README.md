# Infrastruktur IT Klinik Sehat Sentosa

**Kelompok 01 · Administrasi Server · S1 Informatika, UPN "Veteran" Yogyakarta**

Repositori ini berisi konfigurasi infrastruktur server, skrip automasi, pemantauan sistem, serta dokumentasi teknis untuk layanan operasional internal **Klinik Sehat Sentosa** (lingkungan simulasi akademik dengan data pasien *dummy*).

---

## Ringkasan Sistem & Arsitektur

Infrastruktur dibangun menggunakan arsitektur **Single-Node Cloud VPS** berbasis **Ubuntu Server 24.04 LTS** di **Microsoft Azure** dengan zona DNS lokal `kel01.lab`. Seluruh layanan inti dikonsolidasikan pada satu instance server dengan isolasi hak akses pengguna, aturan firewall berlapis, dan pemantauan terpusat.

### Spesifikasi Server & Layanan

| Parameter | Detail |
| :--- | :--- |
| **Hostname** | `srv-klinik-kel01` |
| **Sistem Operasi** | Ubuntu Server 24.04 LTS |
| **Alamat IP** | `172.16.0.4` (Privat) / `20.211.80.67` (Publik) |
| **Zona DNS** | `kel01.lab` (`www`, `db`, `mon`) |

### Topologi Layanan

```text
                        Klien Klinik / Admin IT
                        /          |          \
                HTTPS :443     Samba :445   Grafana :3000
                      /            |            \
        +----------------------------------------------------+
        |            srv-klinik-kel01 (Azure VPS)            |
        |                                                    |
        |  [BIND9 DNS :53] ---> [Nginx Reverse Proxy :443]   |
        |                              |                     |
        |                              v (127.0.0.1:5432)    |
        |                       [PostgreSQL DB]              |
        |                              |                     |
        |       [Samba :445]           v (pg_dump / tar)     |
        |             +--------> [Backup Storage]            |
        |                                                    |
        |  [node_exporter] ---> [Prometheus] ---> [Grafana]  |
        +----------------------------------------------------+
```

### Komponen Utama

1. **Resolusi Nama (BIND9):** Mengelola zona otoritatif `kel01.lab` untuk memetakan layanan internal (`kel01.lab`, `www.kel01.lab`, `db.kel01.lab`, `mon.kel01.lab`).
2. **Portal Web & SSL (Nginx):** Melayani portal pendaftaran pasien berbasis HTTPS (TLS 1.2/1.3 dengan sertifikat *self-signed*) serta pengalihan otomatis dari HTTP (port 80).
3. **Basis Data (PostgreSQL):** Menyimpan data registrasi dan kunjungan pasien pada database `app_klinik` dengan pembatasan akses lokal (`127.0.0.1`).
4. **Berbagi Berkas (Samba):** Menyediakan direktori berbagi dokumen klinik dengan kontrol akses berbasis grup divisi (`administrasi` dan `medis`).
5. **Keamanan & Hardening:** Kombinasi Azure Network Security Group (NSG), UFW (*default deny incoming*), autentikasi SSH berbasis kunci (*password login disabled*), Fail2ban, serta pembatasan hak `sudo` dan atribut `chattr +i` pada berkas konfigurasi inti.
6. **Monitoring & Backup:** Pengumpulan metrik sistem melalui `node_exporter`, Prometheus, dan Grafana beserta skrip pencadangan harian otomatis untuk database dan berkas Samba.

---

## Struktur Repositori

```text
proyek-klinik/
├── README.md                  # Dokumentasi utama proyek & arsitektur sistem
├── PANDUAN.md                 # Panduan alur kerja tim, pembagian peran, & tahapan
├── 0-baseline-srv/            # Konfigurasi jaringan baseline Netplan VPS Azure
├── 1-jaringan-web/            # Konfigurasi DNS BIND9, Nginx HTTPS, dan kode portal
├── 2-data/                    # Skema PostgreSQL, pg_hba.conf, dan konfigurasi Samba
├── 3-keamanan-automasi/       # Aturan UFW, hardening SSH, Fail2ban, & playbook Ansible
├── 4-monitoring-backup/       # Konfigurasi Prometheus, Grafana, & skrip backup/restore
└── docs/                      # Diagram topologi, runbook, dan bukti pengujian tiap tahap
```

---

## Cara Akses & Pengujian Cepat

Untuk mengakses domain internal `kel01.lab` dari perangkat klien, arahkan resolver DNS ke `20.211.80.67` atau tambahkan entri berikut pada berkas `hosts` klien:

```text
20.211.80.67    kel01.lab www.kel01.lab db.kel01.lab mon.kel01.lab
```

### Verifikasi Layanan

* **Uji Resolusi DNS:**
  ```bash
  dig @20.211.80.67 kel01.lab +short
  ```
* **Uji Pengalihan HTTP ke HTTPS:**
  ```bash
  curl -I http://kel01.lab
  curl -Ik https://kel01.lab
  ```
* **Akses Portal Web:** Buka `https://kel01.lab` melalui peramban web.

---

## Tim Pengembang (Kelompok 01)

| Anggota | Fokus Implementasi |
| :--- | :--- |
| **Dimas** | Fondasi VPS Azure, DNS BIND9, Web Nginx HTTPS, Monitoring & Backup |
| **Alya** | Basis Data PostgreSQL & Berbagi Berkas Samba |
| **Zaky** | Hardening Keamanan (UFW, SSH, Fail2ban) & Automasi |
| **Anjani** | Dokumentasi Teknis, Diagram, Runbook, & Quality Assurance |

> Untuk rincian alur kerja Git, pembagian tahapan proyek (Tahap 0–9), serta daftar checkpoint snapshot, silakan merujuk pada berkas **[PANDUAN.md](./PANDUAN.md)**.