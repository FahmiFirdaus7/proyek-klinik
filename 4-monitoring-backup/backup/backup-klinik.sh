#!/usr/bin/env bash
# Backup harian Klinik Sehat Sentosa: PostgreSQL (app_klinik) + folder Samba.
# Pasang di /usr/local/bin/backup-klinik.sh (root, chmod 750).
set -euo pipefail

BACKUP_ROOT=/var/backups/klinik
DB_NAME=app_klinik
SAMBA_DIR=/srv/samba/klinik        # SESUAIKAN dengan path share Samba dari Tahap 4
RETENTION_DAYS=7
METRIC_DIR=/var/lib/prometheus/node-exporter
LOG=/var/log/klinik-backup.log

umask 077
TS=$(date +%Y%m%d-%H%M%S)
DEST="$BACKUP_ROOT/$TS"
START=$(date +%s)

write_metric() {  # $1 = status (1 ok / 0 gagal)
  mkdir -p "$METRIC_DIR"
  local tmp; tmp=$(mktemp "$METRIC_DIR/.backup.XXXXXX")
  {
    echo "klinik_backup_last_run_status $1"
    echo "klinik_backup_last_run_timestamp_seconds $(date +%s)"
    if [ "$1" = "1" ]; then
      echo "klinik_backup_last_success_timestamp_seconds $(date +%s)"
      echo "klinik_backup_duration_seconds $(( $(date +%s) - START ))"
    elif [ -f "$METRIC_DIR/backup.prom" ]; then
      grep -E '^klinik_backup_last_success_timestamp_seconds' "$METRIC_DIR/backup.prom" || true
    fi
  } > "$tmp"
  chmod 644 "$tmp"
  mv "$tmp" "$METRIC_DIR/backup.prom"
}

log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
trap 'log "GAGAL pada baris $LINENO"; write_metric 0' ERR

mkdir -p "$DEST"
log "Mulai backup -> $DEST"

# 1. Dump PostgreSQL (format custom, sudah terkompresi)
runuser -u postgres -- pg_dump -Fc "$DB_NAME" > "$DEST/db-$DB_NAME.dump"
log "Dump database selesai ($(du -h "$DEST/db-$DB_NAME.dump" | cut -f1))"

# 2. Arsip folder Samba
tar -czf "$DEST/samba.tar.gz" -C "$(dirname "$SAMBA_DIR")" "$(basename "$SAMBA_DIR")"
log "Arsip Samba selesai ($(du -h "$DEST/samba.tar.gz" | cut -f1))"

# 3. Checksum untuk verifikasi integritas
( cd "$DEST" && sha256sum db-"$DB_NAME".dump samba.tar.gz > SHA256SUMS )

# 4. Rotasi: hapus backup lebih tua dari RETENTION_DAYS
find "$BACKUP_ROOT" -mindepth 1 -maxdepth 1 -type d -mtime +"$RETENTION_DAYS" -exec rm -rf {} +

write_metric 1
log "Backup selesai dalam $(( $(date +%s) - START )) detik"
