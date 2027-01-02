# T2: OSA as it is on the church pan with Qwen4 in every role (2 Jan 2027, 16:07 to 18:00): NOT PASSED

Input: the original footage is the left half of the project page's in_sacred_heart_church_comparison.mp4
(Sacred Heart Church, Chapra): 1280x720, 425 frames at 30 fps, 14.2 s; the camera pivots.

Attempt 1 (16:07): stopped by hand before SAM 3: Magnitude held the card, SAM 3 on the GPU would have OOM'd.
Attempt 2 (16:08, SAM 3 on the CPU): cameras 128 of 128 at 0.867 px with trajectory jumps at frames 24 to 40 and
more; world at 470.9 s: one size reference twice (the green door 2.1 m), scale 1.0, no agreement possible;
vocabulary answered (walls, vaulted ceiling, tiled floor, column, pew, arched window, rosette, clerestory, fan,
lamp...). SAM 3 on the CPU (8 threads): stopped by hand after 66 min, 128 frames not finished.
Attempt 3 (17:28, SAM 3 on the GPU through the handoff, 128 frames): card free in 7 s; SAM 3 ran 201 s, then CUDA
out of memory (700 MB wanted, 157 MB free; no other tenant: the session itself outgrew the 11.6 GB card).
Attempt 4 (17:55, 64 frames): cameras 25 of 64 at 0.728 px, trajectory jumps at frames 50 to 59 (sparse sampling
hurts a pivoting camera); world 713.4 s; SAM 3 out of memory again: 8.83 GB allocated by PyTorch plus 1.54 GB
reserved but unallocated (fragmentation); 770 MB wanted, 269 MB free.

Reading: OSA's observation step does not fit this card at 1280x720 with the local model in the loop. Levers, in
order of cost: the allocator (PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True, the 1.54 GB reserved-unallocated),
the working width (960 px instead of 1280: 0.56 of the pixels), then fewer frames, then the CPU (66 min and
unfinished). None applied by hand: the keeper's OOM rule (Phase 1) takes them in this order. The local model's
owner answers were the weak part on both footage: one reference twice, no disagreement check possible.
Handoff, measured: card free 3 to 7 s; Magnitude back ready 3.0 s; the 503 race when the restart was not awaited.
