# T0: OSA's own replay on this box (2 Jan 2027, 15:57)

Command: cmd.txt (pytest -m slow with --basetemp inside this folder). Run folder: pytest-tmp/test_replay0/run.

Numbers (from output/report.json and log.jsonl):
- 2.5 minutes end to end on 16 threads (OSA's README: about 9 to 10 minutes on two cores). No model call: the agent
  replies are the recorded ones (usage counts calls, tokens are placeholders: 4 owner calls, 16 author calls).
- Cameras: 40 of 40 frames at 0.54 px (the README's number, asserted by the test).
- Sun: 210 deg azimuth, 40 deg elevation, against the truth 215 and 42.
- Silhouette IoU: ground 0.962, houses 0.919, 0.940, 0.939, fountain 0.895, cart 0.683, trees 0.705, 0.811, 0.682.
- Physical findings: none. Proxies left: none. First revision accepted; judge 11 wins, 0 losses, 1 tie of 16 planned.
- Output: scene.blend, scene.glb, comparison.png, generators/ (one file per component).

What it proves: the pipeline (frames, COLMAP, masks, association, planning packaging, authoring, assembly, lighting
fit, audits, blind judge, export) runs on this box with bpy 5.3.1 on Python 3.13. It says nothing about
reconstruction quality: the clip is synthetic, its masks exact, its agent replies recorded (OSA's own caveat).
