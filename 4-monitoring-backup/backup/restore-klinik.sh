#!/usr/bin/env bash
# Uji restore: memulihkan backup ke database SEMENTARA dan folder sementara,
# lalu mencetak durasi (bukti RTO). Tidak menyentuh data produksi.
# Pakai: sudo restore-klinik.sh [/var/backups/klinik/<timestamp>]
set -euo pipefail

BACKUP_ROOT=/var/backups/klinik
SRC="${1:-$(ls -1d "$BACKUP_ROOT"/*/ | sort | tail -n 1)}"
SRC="${SRC%/}"
TEST_DB=app_klinik_restore
TEST_DIR=/tmp/restore-samba-test
START=$(date +%s)

echo "Sumber backup : $SRC"

echo "[1/4] Verifikasi checksum"
( cd "$SRC" && sha256sum -c SHA256SUMS )

echo "[2/4] Restore database ke $TEST_DB"
runuser -u postgres -- psql -qc "DROP DATABASE IF EXISTS $TEST_DB;"
runuser -u postgres -- psql -qc "CREATE DATABASE $TEST_DB;"
runuser -u postgres -- pg_restore --no-owner -d "$TEST_DB" "$SRC"/db-app_klinik.dump

echo "[3/4] Validasi isi database"
for t in users patients visits; do
  n=$(runuser -u postgres -- psql -d "$TEST_DB" -Atc "SELECT COUNT(*) FROM $t;")
  echo "  tabel $t: $n baris"
done

echo "[4/4] Ekstrak arsip Samba ke $TEST_DIR"
rm -rf "$TEST_DIR"; mkdir -p "$TEST_DIR"
tar -xzf "$SRC"/samba.tar.gz -C "$TEST_DIR"
echo "  jumlah file: $(find "$TEST_DIR" -type f | wc -l)"

ELAPSED=$(( $(date +%s) - START ))
echo "RESTORE BERHASIL. Durasi (bukti RTO): ${ELAPSED} detik"

# Bersihkan database uji
runuser -u postgres -- psql -qc "DROP DATABASE IF EXISTS $TEST_DB;"
