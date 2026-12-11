# Bukti Tahap 2 - PostgreSQL
Pemilik tahap: Alya
Diuji oleh: Jia
Tanggal uji: 11 Des 2026, 12:04 UTC

## Ringkasan
Database PostgreSQL 16 berjalan dan hanya menerima koneksi dari localhost.

## Bukti

| File | Perintah | Hasil |
|------|----------|-------|
| status-layanan.txt | systemctl status postgresql | active (exited), normal untuk postgresql di Ubuntu |
| pg-lsclusters.txt | pg_lsclusters | cluster main, port 5432, status online |
| pg-user-db.txt | \du dan \l (psql) | database app_klinik ada; user database: app_klinik dan postgres |
| pg-hba.txt | grep -v '^#' pg_hba.conf | koneksi jaringan hanya dari 127.0.0.1 dan ::1 dengan scram-sha-256 |