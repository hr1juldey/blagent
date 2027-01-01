Reference kit. Tested on bpy 5.3.1 headless (not in the GUI).
Run: pip install bpy==5.3.1 pytest (Python 3.13); PYTHONPATH=src pytest -q tests
First job: run scripts/gui_probe.py inside the GUI Blender and check section A1 against its log.
