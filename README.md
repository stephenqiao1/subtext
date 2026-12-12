# subtext

Everything in speech that the script doesn't say.

## Research question

Can a two-speed code, learned only by rebuilding real conversation from plain
transcripts, capture both the overall feel of speech and its small sounds
(breaths, laughs, hesitations), and can a predictor then choose both from the
script alone?

No labels. No audio tags. Nobody tells the model where a sigh goes.

## What gets built

- **Slow code** (one per phrase): tone, rhythm, mood.
- **Fast code** (several per second): breaths, laughs, hesitations.
- **Predictor**: reads only the script and picks both codes.
- All three are added to [F5-TTS](https://github.com/SWivid/F5-TTS).

The two-speed code itself is not new (see `notes/papers.md`). The contribution
is the combination on a modern model with conversational data, plus a way to
score whether sounds land in sensible places.

## Status

| Stage | State |
| --- | --- |
| 1. Pick one question | Done |
| 2. Read the papers | Done (AI-extracted notes, spot-checked) |
| 3. Rerun a baseline | Done: 2.13% word error rate, 0.674 SIM-o on LibriSpeech-PC test-clean - see `docs/stage3.md` |
| 4. Tiny experiment | **In progress.** Step 1 (control fine-tune) ran: word errors 2.27% to 2.48%, voice match 0.675 to 0.667, no change in fillers. Rerun at five times the learning rate: 2.59%, 0.664, still no change in fillers - see `docs/stage4.md` |
| 5. Scale it up | Not started |
| 6. Write and share | Not started |

## Layout

```
LOG.md            research log, one dated entry per session
docs/stage3.md    checklist for getting the baseline running
docs/stage4.md    what is ready and open for the first experiment
docs/data.md      datasets, access and licence rules
notes/papers.md   notes on the ten core papers
scripts/          setup, data, fine-tuning and evaluation scripts
splits/           saved train/test splits (conversation ids only)
results/          small result files from runs (numbers and settings, no audio)
baseline/         one command to rerun the baseline, with instructions
src/subtext/      project code (empty until stage 4)
external/         F5-TTS checkout (not in git)
data/             audio (not in git)
```

## Quick start

On a machine with conda (the evaluation needs an NVIDIA GPU; the rest also runs on a Mac):

```bash
bash scripts/setup_env.sh     # creates the env, installs F5-TTS
conda activate subtext
bash scripts/smoke_test.sh    # generates one clip to prove the setup works
bash scripts/run_eval.sh full # reproduces the paper's test-clean numbers (NVIDIA only)
```

## Licences to keep in mind

- F5-TTS code is MIT. Its released weights are CC-BY-NC (research use only).
- Open Yap 1K forbids redistribution and identifiable voice clones.
