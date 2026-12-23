# The live Blender lanes

When to read: before ANY step that touches the owner's running Blender. Read it whole; every rule here cost an evening.

## Two bridges
1. The Blender Lab bridge, 9877: request = JSON + ONE NUL byte, response = JSON + NUL (`rt()` in
   `src/blagent/scene/blender_lane.py`). It returns status, stdout, stderr, message.
2. Its context runs operators such as the glTF importer: use it for anything that runs an operator or whose error text
   you need.
3. The pump, 7701: `bpy_exec` in a fresh namespace, no error text, about 50 ms a call. Fine for reads and plain builds.
4. RELOADING A FILE INSIDE THE PUMP KILLS IT: the port keeps listening and every call after it is a silent no-op (23 Dec,
   20:29). Never `open_mainfile` through 7701; the owner opens the file, a script iterates it in place.
5. `alive(port)` says whether a bridge answers; `blagent scene lane [--port]` prints `{"alive": true, "file": "<open file>"}`.

## What the error text means
1. `Error: Please select a file` from the glTF importer means THE FILE DOES NOT EXIST: the asset was never compiled (`02`).
2. A call that returns nothing through 7701 is not success: check `alive`, then the file's mtime, then use 9877 for the text.
3. The owner's window is his: never click a dialog in it (Save changes?), never switch his file.

## Recovery (the pump died)
1. Find the port owner: `ss -tlnp | grep :<port>`; kill by that pid, never by name.
2. Relaunch as a background process: `~/.local/bin/blender <abs file.blend> --python <abs bridge>.py --window-geometry 60 60 1500 940`
   (the project's launcher: `scripts/launch_blender.sh gui`).
3. Export the display variables first from `/proc/<firefox pid>/environ`: DISPLAY, WAYLAND_DISPLAY, XDG_RUNTIME_DIR,
   DBUS_SESSION_BUS_ADDRESS.
4. Paths absolute; the port answers in about 5 s; check `alive` before the first call.
5. Never schedule live work as the only path: the checks run on files (`08`); a dead lane costs a relaunch, never a redo.

## Files and paths
1. Files for Blender go under the home dir (the project dir, `~/.cache`), never /tmp: its /tmp is sandboxed and the importer
   reports the file missing.
2. Results go in the project dir (`out/`), read back by path; a path in chat is not delivery.

## Screenshots and the window
1. A screenshot: `bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=4)`, then `bpy.ops.screen.screenshot(filepath=...)`
   under `temp_override(area=<VIEW_3D area>)`. One look, after the numbers (`08`).
2. Frame the view with `region_3d.view_location`, `view_distance`, `view_rotation = (target - eye).to_track_quat("-Z", "Y")`.
3. Never touch overlays, preferences or addons; never `read_homefile` or factory settings in his window (a headless worker
   may: `read_factory_settings(use_empty=True)` is for a fresh build process only).
4. The owner watches the window: switch `window.scene` to what he must see and read the scene name back.
5. No TTS, no Firefox: the report is text and files.

## Laws for live work
1. No Blender work 12:00 to 18:00 IST. CPU at most 8 threads. Nothing here needs the GPU.
2. While the owner works in the file, you do not open, read or change it: ask, or work in a copy (`04`).

## Verify
```
cd /home/riju279/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run pytest tests/scene/test_blender_lane.py -q
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run blagent scene lane          # {"alive": true, "file": "<the open file>"}; never while he works in it
```
