# Baseline: one folder, one command

Reruns the stage 3 baseline: plain F5-TTS (`F5TTS_v1_Base`), scored on
LibriSpeech-PC test-clean.

```
bash baseline/run.sh full
        |
        v
 speed check -> setup_env.sh -> smoke_test.sh -> run_eval.sh -> baseline/results/
 (Hugging Face)  (env + F5-TTS)  (one test clip)  (generate + score)  (two summary files)
```

`run.sh` holds no logic of its own beyond the speed check and installing
conda if missing. The real work is in `scripts/`.

## Expected numbers

| Run | Word error rate | SIM-o (voice match) |
| --- | --- | --- |
| `full` (1127 utterances), 2026-11-25 | 2.13% | 0.674 |
| `subset` (200 utterances), 2026-11-25 | 2.26% | 0.675 |

A rerun should land within a few hundredths of these. Far off means the
setup is wrong. Details in `docs/stage3.md`.

## When to rerun it

The baseline already passed, so it does not need running again by itself.
Rerun it when:

- the F5-TTS checkout moves off commit 600e5fd;
- a new kind of machine or a new PyTorch version is used;
- a fine-tuned model looks odd and you want to rule out the scoring.

## On the Mac

```bash
bash baseline/run.sh
```

Runs setup and the test clip (about a minute once everything is downloaded),
then stops: the scoring code needs an NVIDIA GPU.

## On a rented GPU (about $0.20 an hour, under $1 in total)

All on the Mac unless marked.

```bash
# 1. Find a machine. Cheapest first.
vastai search offers 'gpu_name=RTX_3090 num_gpus=1 inet_down>500 disk_space>=60 reliability>0.98' -o 'dph+' --limit 5

# 2. Rent it. OFFER_ID is the ID column from step 1.
vastai create instance OFFER_ID --image pytorch/pytorch:2.8.0-cuda12.8-cudnn9-runtime --disk 60 --ssh --direct

# 3. Wait until it shows "running", then get the login command.
vastai show instances
vastai ssh-url INSTANCE_ID        # prints ssh://root@HOST:PORT
ssh -p PORT root@HOST

# 4. On the rented machine.
apt-get update && apt-get install -y git wget
git clone https://github.com/stephenqiao1/subtext.git && cd subtext
bash baseline/run.sh subset       # a few minutes; check the numbers look sane
bash baseline/run.sh full         # about 20 minutes

# 5. Back on the Mac: copy the summaries, then destroy the machine.
scp -P PORT -r root@HOST:subtext/baseline/results baseline/
vastai destroy instance INSTANCE_ID
vastai show instances             # must say "No instances found"
```

If `run.sh` says the download speed is too slow, destroy the machine and
rent another. Then add an entry to `LOG.md`.

## What has been tested

- `run.sh` on the Mac, 2026-12-12: speed check, setup, test clip, clean stop.
- The three scripts it calls, on a rented RTX 3090, 2026-11-25.
- Not tested: `run.sh` itself on a rented machine (the conda install, the
  scoring step through the wrapper, copying summaries). The rental commands
  above: the search was run; create, ssh, scp and destroy were not run this
  session, and the Docker image was only checked to exist.
