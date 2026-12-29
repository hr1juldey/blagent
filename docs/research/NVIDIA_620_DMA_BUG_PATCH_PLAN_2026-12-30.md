# NVIDIA 620 open module DMA-mapping bug — parked patch plan (30 Dec 2026)

Status: PARKED by owner 30 Dec 2026 ("don't execute now, too dangerous; wait for
upstream merge"). Nothing applied. Machine on driver 620.85.02 open, Pop!_OS 24.04,
kernel 7.3.9-76070309-generic, RTX 3060 12 GB.

## What the bug is

Upstream: NVIDIA/open-gpu-kernel-modules PR #1542 (open, not merged), PR #1532 (open),
issues #1540, #1453, #1697, #1730, bazzite #6398.

- 620.x corrupts GPU VA bookkeeping on sub-page partial unmaps (three tables at
  different granularities, #1532 analysis).
- `intermapRegisterDmaMapping()` failure path unlinks the VirtualMemory from
  `DevMemoryTable` unconditionally, even when the node was inserted by an earlier
  call (#1542). The table corrupts; next unlink/walk either page-faults in
  `btreeUnlink` or spins holding the RM lock (desktop freeze); ours ended in
  NV_ERR_INVALID_DEVICE -> Xid 79 + Xid 154 -> reboot (29 Dec 14:40 first error;
  Xid 79 at 03:09:14; next boot Xid 79 at 03:29:36).
- Trigger on this machine: flatpak Blender background starts; errors begin ~30 s
  after a start. Single sequential starts are enough; concurrency is not required.
- Once `intermapRegisterDmaMapping` appears in the log, that boot is corrupt: reboot.

## Upstream status at park time (30 Dec 2026)

- PR #1542 (mapping_list.c, +6 -1): open, mergeable_state clean, last update
  29 Dec 2026 11:44 UTC. Commenter confirms fix on 620.85.02 via DKMS.
- PR #1532 (partial unmap granularity, +350 -7, 4 files): open, review ongoing,
  last update 29 Dec 2026 20:55 UTC.
- Newer branch 621.73.03/.04/.07 exists (latest 18 Dec 2026) but mapping_list.c is
  unchanged since 620.70.06 (still the unconditional btreeUnlink) and #1532's helper
  is absent -> 621 does not fix it.
- Pop/Ubuntu repo: no nvidia-driver-621; newest is still 620.85.02 (open only).

## Trigger knowledge (for reference)

- Workloads reported: Proton/DXVK/Vulkan games at high VRAM, Substance Painter with
  4K textures, VR titles; deterministic in some cases (~50 s after scene load).
- Not heat/power/OOM (faults logged with GPU idle, 16 W, no OOM).
- Avoiding concurrency does NOT remove the trigger; avoiding flatpak Blender does.

## Options considered

1. Wait for upstream merge / fixed driver (owner choice; watcher job daily).
2. DKMS-patch PR #1542 into /usr/src/nvidia-620.85.02 (small, reversible):
   see steps below.
3. Downgrade to 580-proprietary (repo has it): 580 branch lacks the bad unlink but
   is a downgrade + repeats the driver-switch choreography (AVOID unless 1/2 fail).

## Patch plan (only when owner says go; gate after each step)

0. Pre-checks: `ls /usr/src/nvidia-620.85.02`; `dkms status` shows nvidia/620.85.02
   installed for 7.3.9; Secure Boot state (`mokutil --sb-state`); disk free.
1. Backup: copy `/usr/src/nvidia-620.85.02/src/nvidia/src/kernel/rmapi/mapping_list.c`
   and the installed `/lib/modules/7.3.9-76070309-generic/updates/dkms/nvidia.ko.zst`
   to `~/.hermes/backups/nvidia-620-patch-2026-12-30/`. Fetch PR #1542 diff
   (`curl -L https://github.com/NVIDIA/open-gpu-kernel-modules/pull/1542.diff`).
2. Apply patch to the /usr/src copy; verify the diff is exactly the +6 -1 hunk.
3. `sudo dkms build -m nvidia -v 620.85.02 -k 7.3.9-76070309-generic` ONLY
   (build, not install). If build fails -> restore source, stop; system unchanged.
4. Only after clean build: `sudo dkms install -m nvidia -v 620.85.02 -k 7.3.9-76070309-generic --force`.
5. Reboot. Verify `grep -c intermapRegisterDmaMapping` after one flatpak Blender run
   (errors may still log; goal is no btreeUnlink/freeze/Xid).
6. Rollback: restore backup mapping_list.c, `dkms install --force`, reboot; or
   `apt-get install --reinstall nvidia-kernel-source-620-open nvidia-dkms-620-open`.
7. Note: any driver apt upgrade overwrites the patch; keep the diff to re-apply.

## Guardrails learned from 28 Dec

Never `apt purge ~nvidia`, never `apt autoremove` during a switch, never install gdm3
beside cosmic-greeter, one atomic apt transaction, do not apt upgrade in the same
session.
