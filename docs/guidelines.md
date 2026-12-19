# What went wrong, and what is right

One rule each, from measured faults (19 Dec 2026). Read this when a sync, a voice render or a solid behaves unlike what was asked.

## The Blender file

**Wrong:** naming `sequence_editor.channels[c - 1]` for strip channel c.
**Right:** the row that holds strip channel c IS `channels[c]`; channels[0] holds nothing. Channel names are unique per scene: a stale copy of a name on another row gets its default back first. Fault seen: every label one row high, 202 voice strips showing under "MUSIC songs".

**Wrong:** a scene strip ending at the scene's own measured length.
**Right:** a scene's picture ends where the next scene's picture starts (`scene_cuts`). A song may run past the cut on its own row; two scene strips on one row make the bridge push one onto the voice row.

**Wrong:** sound strips only in the Edit scene.
**Right:** in 5.3 the sequencer has no scene of its own; it shows the window's scene. Every shot scene carries the sound for its own time range, on the same named rows.

**Wrong:** claiming sound because strips exist.
**Right:** `bpy.ops.sound.mixdown(filepath, container='FLAC', format='S16', channels='MONO')` with the window on that scene, then RMS per one-second window. "Speech in 1055 of 1541 seconds" is a claim; "it should play" is not.

**Wrong:** a relative path handed to Flatpak Blender.
**Right:** absolute paths for the .blend and every `--python` script. Fault seen: Blender resolved them under `/app/blender/`, opened nothing, the bridge never started, and the owner saw an empty file.

**Wrong:** killing Blender by a `pgrep -f` pattern inside the launch command.
**Right:** kill the pid that listens on 9841, then launch in a separate command. The pattern matched its own shell.

**Wrong:** a one-sentence line rendered as `<line id>~1.wav` and looked up as `<line id>.wav`.
**Right:** a one-sentence line's job id IS the line id; the sync finds both shapes.

## Voices

**Wrong:** a caption much longer than the text.
**Right:** parler drops the words when the description dwarfs the text; greedy decode repeats the silence. Same words, one-clause caption, and a silence gate (rms < -40 dBFS is a dropped sentence, never "quality ok").

**Wrong:** nudging each line's emotion on its own.
**Right:** the emotion is a path through the scene around its breaking event (the hardest sfx by meaning), and continuity is measured as the junction gap between consecutive lines of one speaker plus the steepest slope per second.

**Wrong:** one male and one female voice for thirteen characters and calling it the cast.
**Right:** the Parler stand-in proves the mechanism (rows, timing, sync, proof of sound). Film voices are Dhee-Indic-F5 clones from owner-supplied references per character and context; "a bunch of newsreaders" is the correct verdict on anything less.

## Solids (sand3d)

**Wrong:** writing bpy for a part.
**Right:** a sand3d program: head function first in the file's name, details below, every verb returns a named object. Read sand3d `docs/api.md` whole before writing.

**Wrong:** a digest over geometry alone.
**Right:** geometry, placement, named attributes, material once set, and the joint record: `pose()` writes the angle into the joints, not into the transform, so the open machine must digest differently from the closed one.

**Wrong:** an open mesh accepted.
**Right:** every mesh a program builds is closed (no boundary edge, no non-manifold edge) with positive volume, or `s3d run` exits 1.

**Wrong:** measuring inside the process that built it.
**Right:** two fresh Blender processes, hash seeds 0 and 1, the second in reverse order, must print the same digest; `tests/golden/bpy-<ver>.json` holds every later commit to it.

## Tests

**Wrong:** a test written so that failure is the expected outcome.
**Right:** tests state what the owner needs over the whole film; a failure means the code is wrong. `board()` returns what it drew so a test can assert "nobody present is missing", never a stroke shape.

## Geometry Nodes (nodekit), measured 19 Dec 2026 on 5.3.0

- A hidden socket is not a missing one: the guard names the property that enables it (Density Max needs
  distribute_method POISSON; Mesh 1/Mesh 2 exist only for DIFFERENCE). Fix the property, never the name.
- Item collections (`closure.input_items`, `bundle_items`, `list_items`, `repeat_items`) take KEYWORD arguments:
  `new(socket_type="GEOMETRY", name="Body")`. Positional ones crash Blender with no traceback.
- Closures, Closure to List and Evaluate Closure match items by name: a list item called "Item" against a closure
  giving "Geometry" evaluates to nothing, silently. Use the closure's names.
- A list is read one item at a time with a constant index; per point variants go through Pick Instance over instances.
- A zone's initial geometry must not depend on the zone's own state; Blender refuses that link (a cycle).
- A digest must not include pointer properties (their repr carries a memory address) or descriptions.
- Build in the owner's Blender one request per program; a job that raised inside the bridge's timer with rollback
  reloaded the file and killed the heartbeat twice before this rule.
- Units: meters at human scale; the evaluated bounds are read after every build (1000 m fails, 100 m flags).
