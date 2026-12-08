#!/usr/bin/env bash
# Local (root-less) development infrastructure for Atlas.
#
# This machine has no root access, so MySQL 8.0 and Redis are installed into
# $ATLAS_INFRA (default: $HOME/atlas-infra) from vendor archives and run as the
# current user. Nothing here touches the project source tree.
#
#   bash scripts/dev_infra_setup.sh          # install + initialise
#   bash scripts/dev_infra_setup.sh start    # start mysqld + redis
#   bash scripts/dev_infra_setup.sh stop     # stop both
#   bash scripts/dev_infra_setup.sh status   # show status
set -euo pipefail

INFRA="${ATLAS_INFRA:-$HOME/atlas-infra}"
MYSQL_VERSION="${MYSQL_VERSION:-8.0.40}"
MYSQL_TARBALL="mysql-${MYSQL_VERSION}-linux-glibc2.17-x86_64-minimal.tar.xz"
MYSQL_URL="https://cdn.mysql.com//archives/mysql-8.0/${MYSQL_TARBALL}"
LIBAIO_URL="http://deb.debian.org/debian/pool/main/liba/libaio/libaio1_0.3.113-4_amd64.deb"
LIBNUMA_URL="http://deb.debian.org/debian/pool/main/n/numactl/libnuma1_2.0.16-1_amd64.deb"
REDIS_VERSION="${REDIS_VERSION:-7.2.5}"
REDIS_URL="https://download.redis.io/releases/redis-${REDIS_VERSION}.tar.gz"

MYSQL_BASE="$INFRA/mysql"
MYSQL_DATA="$INFRA/mysql-data"
MYSQL_SOCKET="$INFRA/mysql.sock"
MYSQL_PORT="${MYSQL_PORT:-3306}"
REDIS_DIR="$INFRA/redis"
REDIS_PORT="${REDIS_PORT:-6379}"
LOG_DIR="$INFRA/logs"

export LD_LIBRARY_PATH="$INFRA/libaio/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"

log() { printf '[infra] %s\n' "$*"; }

install_mysql() {
  if [[ -x "$MYSQL_BASE/bin/mysqld" ]]; then
    log "mysqld already present"
    return
  fi
  mkdir -p "$INFRA" "$LOG_DIR" "$INFRA/libaio"
  log "downloading MySQL ${MYSQL_VERSION}"
  curl -fsSL -o "$INFRA/$MYSQL_TARBALL" "$MYSQL_URL"
  tar -xJf "$INFRA/$MYSQL_TARBALL" -C "$INFRA"
  mv "$INFRA/mysql-${MYSQL_VERSION}-linux-glibc2.17-x86_64-minimal" "$MYSQL_BASE"
  rm -f "$INFRA/$MYSQL_TARBALL"

  log "extracting libaio/libnuma (needed by mysqld, no root to apt-install them)"
  for deb in "$LIBAIO_URL" "$LIBNUMA_URL"; do
    local name="${deb##*/}"
    curl -fsSL -o "$INFRA/$name" "$deb"
    if command -v dpkg-deb >/dev/null 2>&1; then
      dpkg-deb -x "$INFRA/$name" "$INFRA/libaio"
    else
      ( cd "$INFRA" && ar x "$name" && tar -xf data.tar.* -C libaio && rm -f data.tar.* control.tar.* debian-binary )
    fi
    rm -f "$INFRA/$name"
  done

  log "initialising data directory"
  mkdir -p "$MYSQL_DATA"
  "$MYSQL_BASE/bin/mysqld" --no-defaults --initialize-insecure \
    --basedir="$MYSQL_BASE" --datadir="$MYSQL_DATA" \
    --log-error="$LOG_DIR/mysql-init.log" >/dev/null 2>&1
  log "MySQL initialised (root has empty password, loopback only)"
}

install_redis() {
  if [[ -x "$REDIS_DIR/src/redis-server" ]]; then
    log "redis already built"
    return
  fi
  mkdir -p "$INFRA"
  log "downloading and building Redis ${REDIS_VERSION}"
  curl -fsSL -o "$INFRA/redis.tar.gz" "$REDIS_URL"
  tar -xzf "$INFRA/redis.tar.gz" -C "$INFRA"
  mv "$INFRA/redis-${REDIS_VERSION}" "$REDIS_DIR"
  rm -f "$INFRA/redis.tar.gz"
  ( cd "$REDIS_DIR" && make -j"$(nproc)" BUILD_TLS=no >"$LOG_DIR/redis-build.log" 2>&1 )
  log "redis built"
}

mysql_running() {
  [[ -S "$MYSQL_SOCKET" ]] && "$MYSQL_BASE/bin/mysqladmin" --no-defaults \
    --socket="$MYSQL_SOCKET" -uroot ping >/dev/null 2>&1
}

start_mysql() {
  if mysql_running; then log "mysqld already running"; return; fi
  log "starting mysqld on port ${MYSQL_PORT}"
  "$MYSQL_BASE/bin/mysqld" --no-defaults \
    --basedir="$MYSQL_BASE" --datadir="$MYSQL_DATA" \
    --socket="$MYSQL_SOCKET" --port="$MYSQL_PORT" \
    --bind-address=127.0.0.1 --mysqlx=OFF \
    --pid-file="$INFRA/mysqld.pid" \
    --log-error="$LOG_DIR/mysqld.log" \
    --innodb-buffer-pool-size=128M --innodb-flush-method=fsync \
    --skip-name-resolve --default-time-zone=+00:00 \
    --log-bin-trust-function-creators=1 \
    --sql-mode="STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION" \
    >/dev/null 2>&1 &
  for _ in $(seq 1 60); do
    if mysql_running; then log "mysqld ready"; return; fi
    sleep 1
  done
  log "mysqld failed to start; see $LOG_DIR/mysqld.log"
  tail -20 "$LOG_DIR/mysqld.log" || true
  return 1
}

redis_running() {
  [[ -x "$REDIS_DIR/src/redis-cli" ]] && \
    "$REDIS_DIR/src/redis-cli" -p "$REDIS_PORT" ping >/dev/null 2>&1
}

start_redis() {
  if redis_running; then log "redis already running"; return; fi
  log "starting redis on port ${REDIS_PORT}"
  "$REDIS_DIR/src/redis-server" --port "$REDIS_PORT" --bind 127.0.0.1 \
    --daemonize yes --save '' --appendonly no \
    --pidfile "$INFRA/redis.pid" --logfile "$LOG_DIR/redis.log"
  for _ in $(seq 1 30); do
    if redis_running; then log "redis ready"; return; fi
    sleep 1
  done
  log "redis failed to start; see $LOG_DIR/redis.log"
  return 1
}

provision_database() {
  mysql_running || start_mysql
  log "provisioning databases and application user"
  "$MYSQL_BASE/bin/mysql" --no-defaults --socket="$MYSQL_SOCKET" -uroot <<'SQL'
CREATE DATABASE IF NOT EXISTS atlas CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS atlas_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER IF NOT EXISTS 'atlas'@'127.0.0.1' IDENTIFIED WITH mysql_native_password BY 'atlas_local_dev';
CREATE USER IF NOT EXISTS 'atlas'@'localhost' IDENTIFIED WITH mysql_native_password BY 'atlas_local_dev';
GRANT ALL PRIVILEGES ON atlas.* TO 'atlas'@'127.0.0.1';
GRANT ALL PRIVILEGES ON atlas.* TO 'atlas'@'localhost';
GRANT ALL PRIVILEGES ON atlas_test.* TO 'atlas'@'127.0.0.1';
GRANT ALL PRIVILEGES ON atlas_test.* TO 'atlas'@'localhost';
FLUSH PRIVILEGES;
SQL
}

stop_all() {
  if mysql_running; then
    "$MYSQL_BASE/bin/mysqladmin" --no-defaults --socket="$MYSQL_SOCKET" -uroot shutdown
    log "mysqld stopped"
  fi
  if redis_running; then
    "$REDIS_DIR/src/redis-cli" -p "$REDIS_PORT" shutdown nosave || true
    log "redis stopped"
  fi
}

status_all() {
  mysql_running && log "mysqld: running (port $MYSQL_PORT)" || log "mysqld: stopped"
  redis_running && log "redis:  running (port $REDIS_PORT)" || log "redis:  stopped"
}

case "${1:-install}" in
  install) install_mysql; install_redis; start_mysql; start_redis; provision_database ;;
  start)   start_mysql; start_redis ;;
  stop)    stop_all ;;
  status)  status_all ;;
  *) echo "usage: $0 [install|start|stop|status]" >&2; exit 2 ;;
esac
