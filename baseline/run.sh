#!/usr/bin/env bash
# One command for the whole baseline: set up, make a test clip, score F5-TTS
# on LibriSpeech-PC test-clean. It only chains the scripts in scripts/.
#
#   bash baseline/run.sh subset   # 200 utterances, a few minutes: pipeline check
#   bash baseline/run.sh full     # all 1127 utterances, about 20 minutes on an RTX 3090
#
# On a machine with no NVIDIA GPU (the Mac) it stops after the test clip,
# because the F5-TTS scoring code only runs on CUDA.
# Safe to run again: finished steps are skipped or reused.
set -euo pipefail

MODE="${1:-subset}"
ENV_NAME="${ENV_NAME:-subtext}"
MIN_MB_S="${MIN_MB_S:-5}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "$MODE" in subset|full) ;; *) echo "Usage: $0 [subset|full]" >&2; exit 1 ;; esac

HAS_GPU=0
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then HAS_GPU=1; fi

# 0. Download speed from Hugging Face. Some rented machines stall there;
#    better to find out in 15 seconds than halfway through setup.
#    Skip with SKIP_SPEED_CHECK=1.
if [ "${SKIP_SPEED_CHECK:-0}" != 1 ]; then
  BPS="$(curl -sL -o /dev/null --max-time 15 -w '%{speed_download}' \
    https://huggingface.co/SWivid/F5-TTS/resolve/main/F5TTS_v1_Base/model_1250000.safetensors || true)"
  MB_S="$(awk -v b="${BPS:-0}" 'BEGIN{printf "%d", b/1000000}')"
  echo "Hugging Face download speed: about $MB_S MB/s"
  if [ "$MB_S" -lt "$MIN_MB_S" ]; then
    echo "Too slow (under $MIN_MB_S MB/s). On a rented machine: destroy it and rent another." >&2
    exit 1
  fi
fi

# 1. conda. Rented machines often come without it.
if ! command -v conda >/dev/null 2>&1; then
  if [ -x "$HOME/miniconda3/bin/conda" ]; then
    export PATH="$HOME/miniconda3/bin:$PATH"
  elif [ "$(uname -s)" = Linux ]; then
    # Miniforge: the community conda installer, no licence prompt.
    echo "Installing Miniforge into $HOME/miniconda3"
    wget -q -O /tmp/miniforge.sh "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-$(uname -m).sh"
    bash /tmp/miniforge.sh -b -p "$HOME/miniconda3"
    export PATH="$HOME/miniconda3/bin:$PATH"
  else
    echo "conda not found. Install Miniconda first." >&2; exit 1
  fi
fi

# 2. Environment and F5-TTS checkout.
bash "$ROOT/scripts/setup_env.sh"
eval "$(conda shell.bash hook)"
conda activate "$ENV_NAME"

# 3. One test clip.
bash "$ROOT/scripts/smoke_test.sh"

if [ "$HAS_GPU" != 1 ]; then
  echo
  echo "No NVIDIA GPU here, so stopping before the scoring step."
  echo "Setup and the test clip work. For the numbers, see baseline/README.md."
  exit 0
fi

# 4. Generate and score.
bash "$ROOT/scripts/run_eval.sh" "$MODE"

# 5. Keep the two summary files where they are easy to copy back.
SEED="${SEED:-0}"
RES="$ROOT/external/F5-TTS/results/F5TTS_v1_Base_1250000/ls_pc_test_clean/seed${SEED}_euler_nfe32_vocos_ss-1_cfg2.0_speed1.0_${MODE}"
OUT="$ROOT/baseline/results/$(date +%Y-%m-%d)_${MODE}_seed${SEED}"
mkdir -p "$OUT"
cp "$RES/_wer_summary.txt" "$RES/_sim_summary.txt" "$OUT/"
{
  echo "mode: $MODE   seed: $SEED   date: $(date -u +%Y-%m-%dT%H:%MZ)"
  echo "gpu: $(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)"
  echo "F5-TTS commit: $(git -C "$ROOT/external/F5-TTS" rev-parse --short HEAD)"
  echo "subtext commit: $(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
} > "$OUT/run_info.txt"

echo
echo "Summaries copied to $OUT"
echo "Expected for the full set: word error rate about 2.13%, SIM-o about 0.674."
