#!/bin/sh
# BambuForge launcher for Synology DSM.
# Idempotent: safe to run at boot AND as a periodic watchdog (every 5 min) -
# it (re)starts the app only if it isn't already running. Uses a pidfile +
# kill -0 check, which is busybox/POSIX-safe on DSM (pgrep -f is not reliable).
#
# DSM setup: Control Panel -> Task Scheduler
#   1) Triggered Task -> User-defined script -> Event: Boot-up,  User: root
#   2) Scheduled Task  -> repeat every 5 minutes,                User: root
#   Both run:  sh /volume1/apps/bambuforge/deploy/start.sh

APP_DIR=/volume1/apps/bambuforge
PY="$APP_DIR/venv/bin/python3"
PIDFILE="$APP_DIR/app.pid"

# The pidfile survives an unclean shutdown (power loss, crash); after a reboot
# its PID may belong to some unrelated process. Only trust it if that process
# really runs our app.py - otherwise the watchdog would skip the start, and
# `restart` would kill a stranger.
running() {
    PID=$(cat "$PIDFILE" 2>/dev/null)
    [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null \
        && tr '\0' ' ' < "/proc/$PID/cmdline" 2>/dev/null | grep -q "$APP_DIR/app.py"
}

# Called as `restart`, wait for the old process to die first - otherwise
# `kill ...; sh start.sh` races and silently starts nothing.
if [ "$1" = "restart" ] && running; then
    kill "$PID" 2>/dev/null
    i=0
    while running && [ $i -lt 15 ]; do
        sleep 1
        i=$((i + 1))
    done
fi

# Already running? do nothing (this is what keeps the watchdog from spawning
# duplicates).
if running; then
    exit 0
fi

cd "$APP_DIR" || exit 1
echo "$(date '+%Y-%m-%d %H:%M:%S') starting bambuforge" >> "$APP_DIR/app.log"
nohup "$PY" "$APP_DIR/app.py" >> "$APP_DIR/app.log" 2>&1 &
echo $! > "$PIDFILE"
