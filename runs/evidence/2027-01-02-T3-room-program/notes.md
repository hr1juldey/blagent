# T3 room, the program step on real footage (the owner's Room.mp4; 2 Jan 2027)

Input: Room.mp4 (the owner's own room, mapped by hand): 576x1280 portrait, 30 fps, 6539 frames, 218 s.
Frames: 872 png at 4 fps, 432x960 (ffmpeg fps=4,scale=-2:960).
Model: Qwen4 35B-A3B EQ2 on Magnitude. Harness: hitch.smith.program_agent (shell / LOOK / DONE protocol).

Attempt 1 (16:37, effort low): 40 turns, 75 s, 115K prompt tokens, 2.7K completion: the model looked at two
previews, then wrote Qwen tool-call syntax as text 37 times; the harness ran it as shell commands (syntax errors).
No program. Fixed in the harness: the tool-call syntax is parsed (LOOK or command), a reply repeated three times is
nudged once, six times stops the loop; previews at 512 px.

Attempt 2 (16:45, effort low, from the start): 40 turns (the cap), 376 s, 201K prompt tokens, 17K completion
tokens. The model found the frames, wrote phase correlation (pc.py), a global-motion RANSAC program (gm.py) and
Lucas-Kanade tracking programs (traj.py), measured per-frame displacements (pc_disp.npy, pc_conf.npy), an early
trajectory (tr.npy) and a confidence array (cf.npy); at turn 40 it was still building a gridded LK program.
No trajectory.npy: not delivered within the cap.

Reading: at effort low the local model works steadily (no stuck loop after the fix) but needs more than 40 turns
and 6 minutes to deliver on 872 real frames. Next: resume the same conversation for 40 more turns at effort
medium (the effort table's author level); the ledger row records both halves.

Attempt 3 (16:53, resumed from attempt 2's 40 turns, effort medium): 22 turns, 448 s, 515K prompt tokens
(prefix-cached), 22K completion tokens, DONE by the model after checking the artifact's length.
Delivered: trajectory.npy, 872 x 2 (the camera path in image pixels): median step 20.5 px, p90 39.1, max 67.9,
path length 19,077 px. Programs kept in work/: main.py (a 12 px grid of pyramidal Lucas-Kanade points, window 21,
3 levels, plus phase correlation on a 4x downscaled Hanning-windowed pair), smooth.py, gm.py (findEssentialMat,
findHomography with RANSAC), d2.py, t1.py, traj.py.
Whole task: 62 turns, 824 s (13.7 min), 39K completion tokens. The model's first ten turns were spent finding
the frames (relative paths against a different cwd; fixed: absolute paths now).

Reference: COLMAP (pycolmap 4.2, OSA's venv) on every 7th frame, 125 frames: see colmap.log; the score is the
similarity-aligned ATE relative to the reference path length (programs.score with a 3-D truth).

COLMAP reference (17:10): pycolmap 4.2, SIFT, sequential matching, all 872 frames at 4 fps: 2 of 872 registered
(0.254 px, 85 points). Sparse sampling (every 7th frame, 125 frames, exhaustive): 6 of 125. COLMAP does not hold
this footage at 4 fps: white walls, a fast handheld pan, motion blur. Consequences: (1) OSA's observe step
(cameras.solve = COLMAP) would fail on Room.mp4 as sampled; (2) the program's trajectory has no COLMAP reference;
its validation must come from the frames (photometric residual of the warp it implies) or from denser sampling
(30 fps, sequential: hours on CPU, not run). The program path is the only camera path this footage has so far.
