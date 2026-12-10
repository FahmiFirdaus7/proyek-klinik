# Panduan Tahap 6 (Monitoring) dan Tahap 7 (Backup dan Restore)

Jalankan di VPS (`ssh ... fahmi@20.211.80.67`). Satu langkah, satu uji. **Buat snapshot Azure `S5-hardened` sebelum mulai** (ini titik aman).
File di folder ini disalin dulu ke VPS, mis. `scp -i <key> -r 4-monitoring-backup fahmi@20.211.80.67:/opt/klinik/monitoring-backup/`.

> Asumsi yang HARUS dicek: path share Samba di `backup-klinik.sh` (`SAMBA_DIR`) dan nama tabel `users, patients, visits` di `restore-klinik.sh` (dari `main.py`). Tahap 2 dan 4 harus sudah jalan, kalau belum backup akan gagal.

---
## TAHAP 6: Monitoring

### 6.1 Pasang paket
```bash
sudo apt update
sudo apt install -y prometheus prometheus-node-exporter prometheus-alertmanager stress-ng
# Grafana dari repo resmi
sudo apt install -y apt-transport-https software-properties-common wget gpg
sudo mkdir -p /etc/apt/keyrings
wget -q -O - https://apt.grafana.com/gpg.key | gpg --dearmor | sudo tee /etc/apt/keyrings/grafana.gpg > /dev/null
echo "deb [signed-by=/etc/apt/keyrings/grafana.gpg] https://apt.grafana.com stable main" | sudo tee /etc/apt/sources.list.d/grafana.list
sudo apt update && sudo apt install -y grafana
```

### 6.2 node_exporter (hanya localhost + textfile collector untuk metrik backup)
```bash
sudo mkdir -p /var/lib/prometheus/node-exporter
sudo cp node-exporter/prometheus-node-exporter.default /etc/default/prometheus-node-exporter
sudo systemctl restart prometheus-node-exporter
curl -s 127.0.0.1:9100/metrics | head -n 5
```

### 6.3 Prometheus dan Alertmanager (hanya localhost)
```bash
sudo cp prometheus-grafana/prometheus.yml    /etc/prometheus/prometheus.yml
sudo cp prometheus-grafana/alert.rules.yml   /etc/prometheus/alert.rules.yml
sudo cp prometheus-grafana/alertmanager.yml  /etc/prometheus/alertmanager.yml

echo 'ARGS="--web.listen-address=127.0.0.1:9090"' | sudo tee /etc/default/prometheus
echo 'ARGS="--web.listen-address=127.0.0.1:9093 --cluster.listen-address="' | sudo tee /etc/default/prometheus-alertmanager

promtool check config /etc/prometheus/prometheus.yml     # wajib "SUCCESS"
amtool check-config /etc/prometheus/alertmanager.yml
sudo systemctl restart prometheus prometheus-alertmanager
sudo systemctl enable prometheus prometheus-alertmanager prometheus-node-exporter
```

### 6.4 Grafana
```bash
sudo cp prometheus-grafana/grafana-datasource.yml /etc/grafana/provisioning/datasources/prometheus.yml
sudo systemctl enable --now grafana-server
sudo systemctl restart grafana-server
```
Buka `http://20.211.80.67:3000` (login awal `admin`/`admin`, **langsung ganti password**).
Import dashboard: **Dashboards > New > Import > ID `1860`** (Node Exporter Full), pilih datasource Prometheus.

### 6.5 Rapikan firewall
Prometheus, Alertmanager, dan node_exporter kini hanya di localhost, jadi port 9090, 9093, 9100 tidak perlu publik:
```bash
for p in 9090 9093 9100; do sudo ufw delete allow $p/tcp; done
sudo ufw status numbered
```
Lalu hapus ketiga port itu dari loop UFW di `3-keamanan-automasi/ansible/site.yml` agar playbook sama dengan server. Cek juga NSG Azure.

### 6.6 Uji alert (bukti demo)
```bash
# CPU: bebani semua core selama 7 menit, lihat CpuUsageHigh jadi Pending lalu Firing
stress-ng --cpu 0 --timeout 420s

# Disk: isi disk sementara (sesuaikan ukuran agar lewat 80%), lalu hapus
df -h /
sudo fallocate -l 10G /var/tmp/isi-disk.img   # contoh
sudo rm /var/tmp/isi-disk.img
```
Lihat di `http://20.211.80.67:3000` (Alerting) atau lewat tunnel: `ssh -L 9090:127.0.0.1:9090 -L 9093:127.0.0.1:9093 fahmi@20.211.80.67` lalu buka `localhost:9090/alerts` dan `localhost:9093`.
Kalau tidak mau menunggu/mengisi disk, turunkan sementara ambang di `alert.rules.yml` (mis. `> 10`), `sudo systemctl reload prometheus`, ambil bukti, lalu kembalikan.

### Bukti Tahap 6 (simpan ke `docs/bukti/tahap6/`)
```bash
systemctl status prometheus prometheus-node-exporter prometheus-alertmanager grafana-server --no-pager > status-monitoring.txt
promtool check config /etc/prometheus/prometheus.yml > promtool.txt
sudo ufw status verbose > ufw-setelah-tahap6.txt
```
Tambahkan tangkapan layar: dashboard Grafana, halaman Targets (semua UP), dan alert Firing.
Snapshot Azure: **`S6-monitoring`**.

---
## TAHAP 7: Backup dan Restore

### 7.1 Pasang skrip
```bash
sudo cp backup/backup-klinik.sh  /usr/local/bin/backup-klinik.sh
sudo cp backup/restore-klinik.sh /usr/local/bin/restore-klinik.sh
sudo chmod 750 /usr/local/bin/backup-klinik.sh /usr/local/bin/restore-klinik.sh
sudo chown root:root /usr/local/bin/backup-klinik.sh /usr/local/bin/restore-klinik.sh
sudo mkdir -p /var/backups/klinik && sudo chmod 700 /var/backups/klinik
bash -n backup/backup-klinik.sh && bash -n backup/restore-klinik.sh   # cek sintaks
```

### 7.2 Jalankan manual sekali
```bash
sudo /usr/local/bin/backup-klinik.sh
sudo ls -lh /var/backups/klinik/*/
tail -n 5 /var/log/klinik-backup.log
curl -s 127.0.0.1:9100/metrics | grep klinik_backup
```

### 7.3 Jadwalkan harian (02:00)
```bash
sudo cp backup/klinik-backup.cron /etc/cron.d/klinik-backup
sudo chmod 644 /etc/cron.d/klinik-backup
```

### 7.4 Uji restore dan catat RTO
```bash
sudo /usr/local/bin/restore-klinik.sh | tee restore-uji.txt
```
Skrip memverifikasi checksum, memulihkan ke database sementara `app_klinik_restore`, menghitung baris tiap tabel, mengekstrak arsip Samba, dan mencetak **durasi (RTO terukur)**. Database uji dihapus otomatis.

Untuk simulasi bencana saat demo: hapus satu pasien dummy di `app_klinik` (setelah backup), lalu pulihkan dengan `pg_restore --clean --if-exists -d app_klinik <file.dump>` sebagai postgres, dan tunjukkan data kembali. Lakukan di luar jam demo utama dan setelah snapshot.

### 7.5 Rencana DR
| Item | Nilai |
|---|---|
| Jadwal | Harian 02:00 (cron) |
| Isi | Dump `app_klinik` + arsip share Samba + SHA256SUMS |
| Lokasi | `/var/backups/klinik/<timestamp>/` (izin 700, root) |
| Retensi | 7 hari |
| RPO | 24 jam (maksimal data hilang = sejak backup terakhir) |
| RTO | 1 jam (target); isi dengan durasi hasil `restore-klinik.sh` |
| Pemantauan | Alert `BackupTerlambat` bila backup sukses terakhir > 25 jam |
| Keterbatasan | Backup masih satu disk dengan server. Untuk produksi, salin ke Azure Blob/VM lain (`rsync`/`azcopy`) dan enkripsi (`gpg`) |

### Bukti Tahap 7 (simpan ke `docs/bukti/tahap7/`)
`ls -lh` isi backup, `cat /etc/cron.d/klinik-backup`, `restore-uji.txt`, metrik `klinik_backup_*`, dan tangkapan layar alert BackupTerlambat bila disimulasikan.
Snapshot Azure: **`S7-backup`**.

### Setelah selesai
- Salin semua perubahan ke repo (`scp` lalu `git add/commit/push`), jangan commit `.env` atau key.
- Minta Anjani memvalidasi bukti dan nama snapshot sebelum lanjut ke Tahap 8.
- Tahap 8: tambahkan instalasi paket monitoring, `/etc/cron.d/klinik-backup`, dan hapus port 9090/9093/9100 di `site.yml`.
