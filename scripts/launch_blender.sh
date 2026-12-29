#!/usr/bin/env bash
# Launch Blender with the live bridge.
#   ./launch_blender.sh                  -> GUI mode (the bridge inside the window, your input live)
#   ./launch_blender.sh gui <file.blend> -> GUI on that file
#   ./launch_blender.sh headless         -> headless mode (same bridge, no UI)
# The bridge is the blender-live skill's script: the repo's own copy was removed on 25 Dec (c30feff) and this launcher
# kept pointing at it, so every GUI started with no listener. Absolute paths only. The display variables are read from
# any GUI process of the session (a flatpak GUI started without them exits with "Unable to initialize GHOST").
set -euo pipefail
BRIDGE="${BLENDER_BRIDGE:-$HOME/.hermes/skills/blender-live/scripts/blender_lab_bridge.py}"
if [ ! -f "$BRIDGE" ]; then echo "bridge not found: $BRIDGE (set BLENDER_BRIDGE to its path)" >&2; exit 2; fi
MODE="${1:-gui}"
PID="$(pgrep -n -u "$(id -u)" firefox || pgrep -n -u "$(id -u)" wezterm || pgrep -n -u "$(id -u)" ghostty || true)"
if [ -n "$PID" ] && [ -r "/proc/$PID/environ" ]; then
  for v in DISPLAY WAYLAND_DISPLAY XDG_RUNTIME_DIR XDG_SESSION_TYPE DBUS_SESSION_BUS_ADDRESS; do
    val="$(tr '\0' '\n' < "/proc/$PID/environ" | grep "^$v=" | head -1 | cut -d= -f2- || true)"
    [ -n "$val" ] && export "$v=$val"
  done
fi
export DISPLAY="${DISPLAY:-:1}" WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-1}" XDG_SESSION_TYPE="${XDG_SESSION_TYPE:-wayland}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=/run/user/$(id -u)/bus}"
if [ "$MODE" = "headless" ]; then
  exec flatpak run --command=blender org.blender.Blender --background --python "$BRIDGE"
fi
if [ "$#" -ge 2 ]; then
  exec flatpak run org.blender.Blender "$(realpath "$2")" --python "$BRIDGE"
fi
exec flatpak run org.blender.Blender --python "$BRIDGE"
