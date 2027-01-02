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
Attempt 5 (18:13, 64 frames, PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True): cameras 35 of 64 at 0.637 px, no
trajectory jumps, median parallax 4.3 px (a pivoting camera); world 664 s; SAM 3 ran 151 s and then asked for ONE
block of 3.90 GiB while 3.88 GiB was free: 20 MB short. The allocator setting got it past the fragmentation wall
(the earlier 1.54 GB reserved-unallocated) to the real wall: SAM 3's memory attention over frames x objects.
Attempt 6: 32 frames with the allocator (the attention block shrinks about four times); coverage 32 cameras.
Attempt 6 (18:28, 32 frames, allocator on): cameras 15 of 32 at 0.516 px; world 314 s (two calls); SAM 3 out of
memory again, and the telling number: it asked for 4.42 GiB while 4.49 GiB was free, and the block is BIGGER than
at 64 frames (3.90 GiB). So the failing block is not frames x objects: it has the size of SAM 3's own weights
(about 4.4 GB in bf16), which points at a second copy of the model being allocated when the video session starts
(OSA loads Sam3VideoModel, then init_video_session may load it again). It fits only when activations are tiny
(the room: 63 s) and misses by a hair otherwise. To confirm: inspect init_video_session's source in transformers
5.27 (blocked in an unattended turn; next turn). If confirmed, the fix is one line in OSA's segment.py (hand the
loaded model to the session) or loading the model in 8-bit; the keeper's ladder then starts there.
Confirmed 18:42 by an isolated measured run (sam3_where.py on the church's 15 registered frames, 24 prompts):
out of memory again, "tried to allocate 4.42 GiB", peak 10.4 GB allocated before it. The reads of transformers
5.27 show no second copy of the weights (the session keeps frames on the CPU and one cached frame's features;
add_text_prompt takes text only, no cap). The block's size matches the mask logits of the text-conditioned
detection: one mask at 1008 x 1008 in fp32 is 4.07 MB; 24 prompts with dozens of instances each on the first
frame gives about a thousand masks, about 4.2 GB. The room fit with 18 prompts and few instances; the church
has pews and windows by the dozen. So the driver is prompts x instances x mask size, and the lever is the
number of prompts per detection call: chunk the vocabulary (6 prompts at a time) in the keeper's observe.sam3
wrapper by wrapping add_text_prompt, then merge the tracks. No fork of OSA, no loss of coverage.
