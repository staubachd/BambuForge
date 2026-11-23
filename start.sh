#!/bin/sh
# Compatibility shim. Older DSM Task Scheduler entries (boot-up task and watchdog)
# still call /volume1/apps/bambuforge/start.sh - this file existed before the
# rename from bambu-monitor and pointed at the old folder, so after a reboot the
# app silently never came up. The real launcher is deploy/start.sh.
exec sh "$(dirname "$0")/deploy/start.sh" "$@"
