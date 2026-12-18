#!/usr/bin/env bash
# Launch Blender with the frozen blagent bridge.
#   ./launch_blender.sh          -> GUI mode (EEVEE real-time, HUD, your input live)
#   ./launch_blender.sh headless -> headless mode (same ops + socket, no UI)
# Headless is for fast verification/batch lanes; GUI is for watching
# and working alongside the agent. The bridge kernel is identical.
set -euo pipefail
BRIDGE="$HOME/Documents/code/blagent/src/blagent/bridge/blagent_bridge.py"
MODE="${1:-gui}"
export DISPLAY="${DISPLAY:-:1}"
export WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-1}"
export XDG_SESSION_TYPE=wayland
export DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/1000/bus"

if [ "$MODE" = "headless" ]; then
  exec flatpak run --command=blender org.blender.Blender \
    --background --python "$BRIDGE"
fi
exec flatpak run org.blender.Blender --python "$BRIDGE"
