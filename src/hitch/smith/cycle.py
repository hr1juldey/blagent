"""THE ONE COMMAND of the build harness (project-neutral; the house is one project): re-derive, rebuild, audit, looks, one verdict.
usage: PYTHONPATH=src python -m hitch.smith.cycle [look names]   (a project passes its own driver here; today the house: smith.room.room_driver.cycle)"""
import sys
from hitch.smith.room import room_driver as _house
cycle = _house.cycle
if __name__ == '__main__': cycle(*sys.argv[1:])
