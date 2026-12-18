#!/bin/sh
# sfm_colmap_gpu.sh — CUDA COLMAP (conda build) on the walkthrough.
# Usage: sh scripts/sfm_colmap_gpu.sh VIDEO OUTDIR [FPS]
# GPU: SIFT extraction (16k, affine, DSP) + exhaustive matching (loop
# closures). CPU (8 threads, the compute law): the mapper (Ceres BA is
# CPU-only in COLMAP by design). Skips extraction/matching when the
# database already exists. Then read the model with
# scripts/sfm_colmap.py --load.
set -eu
VIDEO="$1"; OUT="$2"; FPS="${3:-3}"
COLMAP="$HOME/.hermes/tools/mamba/envs/colmap/bin/colmap"
mkdir -p "$OUT/frames"
if [ ! -f "$OUT/frames/f0001.png" ]; then
  ffmpeg -v error -y -i "$VIDEO" -vf "fps=$FPS" "$OUT/frames/f%04d.png"
fi
echo "frames: $(ls "$OUT/frames" | wc -l)"
if [ -f "$OUT/colmap.db" ]; then
  echo "db exists: skipping extraction+matching"; SKIP_FEAT=1
else
  SKIP_FEAT=0
fi
if [ "$SKIP_FEAT" = 0 ]; then
  "$COLMAP" feature_extractor \
    --database_path "$OUT/colmap.db" --image_path "$OUT/frames" \
    --ImageReader.camera_model OPENCV \
    --FeatureExtraction.use_gpu 1 --FeatureExtraction.gpu_index 0 \
    --FeatureExtraction.max_image_size 1600 \
    --SiftExtraction.max_num_features 16384 \
    --SiftExtraction.estimate_affine_shape 1 \
    --SiftExtraction.domain_size_pooling 1
  "$COLMAP" exhaustive_matcher \
    --database_path "$OUT/colmap.db" \
    --FeatureMatching.use_gpu 1 --FeatureMatching.gpu_index 0 \
    --FeatureMatching.guided_matching 1
fi
rm -rf "$OUT/sparse"; mkdir -p "$OUT/sparse"
"$COLMAP" mapper \
  --database_path "$OUT/colmap.db" --image_path "$OUT/frames" \
  --output_path "$OUT/sparse" \
  --Mapper.num_threads 8 \
  --Mapper.ba_global_function_tolerance 1e-7 \
  --Mapper.filter_max_reproj_error 2.0 \
  --Mapper.init_min_tri_angle 4.0
for d in "$OUT"/sparse/*/; do
  echo "model $d: $("$COLMAP" model_analyzer --path "$d" 2>/dev/null | grep -E 'Registered images|Points' | tr '\n' ' ')"
done
