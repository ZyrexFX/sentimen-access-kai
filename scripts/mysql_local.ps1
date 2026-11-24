# Menyalakan/mematikan instance MySQL 8 lokal untuk proyek.
#
# Instance ini memakai binary MySQL 8.0 yang terpasang di mesin, tetapi
# datadir-nya terpisah (mysql-data/) sehingga tidak mengganggu service
# MySQL80 atau data pengguna lain. Port 3306 hanya di-bind ke 127.0.0.1.
#
# Catatan: folder datadir TIDAK boleh diawali titik. Pada MySQL 8.0.36
# Windows, datadir seperti ".mysql-data" membuat startup gagal dengan
# "Can't create UNDO tablespace ... already exists".
#
# Contoh:
#   powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 init
#   powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 start
#   powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 status
#   powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 stop

param(
    [ValidateSet("init", "start", "stop", "status")]
    [string]$Action = "status"
)

$ErrorActionPreference = "Stop"

$repo = Split-Path -Parent $PSScriptRoot
$mysqlHome = "C:\Program Files\MySQL\MySQL Server 8.0"
$mysqld = Join-Path $mysqlHome "bin\mysqld.exe"
$mysql = Join-Path $mysqlHome "bin\mysql.exe"
$mysqladmin = Join-Path $mysqlHome "bin\mysqladmin.exe"
$data = Join-Path $repo "mysql-data"
$ini = Join-Path $env:TEMP "sentimen-kai-mysql.ini"
$log = Join-Path $repo "reports\phase_5_mysql.log"

function Test-MySqlPort {
    return [bool](Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue)
}

function Write-MySqlConfig {
    $content = @"
[mysqld]
basedir=$($mysqlHome -replace '\\','/')
datadir=$($data -replace '\\','/')
port=3306
bind-address=127.0.0.1
mysqlx=0
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci
# Pengaman tambahan: undo truncation dimatikan karena pada 8.0.36 dapat
# meninggalkan undo_*_trunc.log yang membuat restart gagal. Tidak dibutuhkan
# untuk data riset dan tidak memengaruhi hasil.
innodb_undo_log_truncate=OFF
log-error=$($log -replace '\\','/')
pid-file=$((Join-Path $data 'mysqld.pid') -replace '\\','/')

[client]
port=3306
default-character-set=utf8mb4
"@
    Set-Content -Path $ini -Value $content -Encoding ASCII
}

switch ($Action) {
    "init" {
        if (Test-Path (Join-Path $data "mysql")) {
            Write-Output "Datadir sudah terinisialisasi: $data"
            exit 0
        }
        if (Test-MySqlPort) {
            throw "Port 3306 sudah dipakai. Hentikan MySQL lain sebelum init."
        }
        New-Item -ItemType Directory -Path $data -Force | Out-Null
        Write-MySqlConfig
        & $mysqld --defaults-file=$ini --initialize-insecure --console 2>&1 | Out-Host
        if ($LASTEXITCODE -ne 0) {
            throw "Inisialisasi MySQL gagal (exit $LASTEXITCODE)."
        }
        Write-Output "Datadir diinisialisasi: $data"
    }
    "start" {
        if (Test-MySqlPort) {
            Write-Output "MySQL sudah berjalan di 127.0.0.1:3306."
            exit 0
        }
        if (-not (Test-Path (Join-Path $data "mysql"))) {
            throw "Datadir belum diinisialisasi: $data. Lihat db/README.md."
        }
        Write-MySqlConfig
        Start-Process -FilePath $mysqld -ArgumentList "--defaults-file=$ini" -WindowStyle Hidden | Out-Null

        $ready = $false
        for ($i = 0; $i -lt 60; $i++) {
            Start-Sleep -Seconds 1
            if (Test-MySqlPort) { $ready = $true; break }
        }
        if (-not $ready) {
            if (Test-Path $log) { Get-Content $log -Tail 15 }
            throw "MySQL gagal start dalam 60 detik."
        }
        Write-Output "MySQL berjalan di 127.0.0.1:3306 (datadir: $data)."
    }
    "stop" {
        if (-not (Test-MySqlPort)) {
            Write-Output "MySQL tidak sedang berjalan."
            exit 0
        }
        & $mysqladmin -h 127.0.0.1 -P 3306 -u root --skip-password shutdown
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Seconds 1
            if (-not (Test-MySqlPort)) { break }
        }
        if (Test-MySqlPort) { throw "MySQL belum berhenti." }
        Write-Output "MySQL dihentikan."
    }
    "status" {
        if (-not (Test-MySqlPort)) {
            Write-Output "MySQL tidak berjalan."
            exit 1
        }
        & $mysql -h 127.0.0.1 -P 3306 -u root --skip-password --default-character-set=utf8mb4 `
            -e "SELECT VERSION() AS versi, @@character_set_server AS charset;"
        Write-Output "Port 3306: listen."
    }
}
