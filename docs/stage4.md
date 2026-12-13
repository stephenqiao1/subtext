# Stage 4: tiny experiment

Step 1 (control run) ran on 2026-12-12; result below. Step 0 was skipped. This page lists what is ready, what is still open, and a proposed
first run. The proposal is Claude's; Stephen has not signed it off.

## The picture

```
 Mac (AWS keys)            rented GPU (vast.ai, rented per session)
┌─────────────────┐       ┌──────────────────────────────────────────┐
│ fetch_open_yap  │ links │ setup_env.sh        F5-TTS + PyTorch      │
│   links         ├──────►│ fetch_open_yap      download + unpack     │
└─────────────────┘       │   download          (about 1 hour)        │
                          │ prep_open_yap.py    cut into clips,       │
                          │                     fillers out of text   │
                          │ F5-TTS prepare_csv_wavs.py + fine-tune    │
                          │ run_eval.sh         same scoring as       │
                          │                     the baseline          │
                          └───────────────┬──────────────────────────┘
                                          │ results, checkpoints
                                          ▼ copy back, then destroy machine
```

Decision (2026-11-27): no kept disk. The data is downloaded again each
session, because disk rent on vast.ai (about $30-50 a month for 150 GB) costs
far more than the hour a download takes.

## Ready

| Piece | State |
| --- | --- |
| Baseline number | Reproduced (stage 3). |
| F5-TTS fork | `stephenqiao1/F5-TTS`, pinned at commit 600e5fd. |
| `scripts/fetch_open_yap.sh` | Tested on the Mac: links made, smallest part downloaded with no AWS keys, checked and unpacked. Not yet run on a rented machine or on all 79 parts. |
| `scripts/prep_open_yap.py` | Tested on the Mac on 2 conversations: 764 clips, 1.8 hours. F5-TTS's `prepare_csv_wavs.py` accepted the output. Not yet run on the full set. |
| Fine-tuning | Run once (step 1). `scripts/finetune_frozen.py`, `scripts/split_open_yap.py`, `scripts/check_b.py`. |

## Open, in order of urgency

1. **The provider deletes its delivery on 26 December 2026.** A private copy
   exists: bucket `subtext-openyap-asd` (us-east-1, public access blocked),
   copied 2026-11-27. Checked 2026-12-12: all 81 files match the provider's
   list by name and size (148.4 GiB). The contents are not yet checked
   against `SHA256SUMS`; `fetch_open_yap.sh` does that on download, so the
   first full download from this bucket settles it. Do it before 26 December,
   while a bad file can still be re-copied. Storage costs about $3.40 a
   month. Still to do: confirm the Data Use Agreement allows keeping a copy.
2. **Only fillers are marked.** In the one part inspected (21 of 1,602
   conversations, 161,256 timed tokens) every token is `word` or `filler`.
   No laugh, cough, noise or breath marks, although the dataset page says
   laughs and coughs are tagged. Check all parts on the first full download.
   If it holds, placement scoring can use fillers directly, and laughs and
   breaths need our own detector or have to leave the question.
3. **Fillers are written in the plain transcript** ("uh," "um," "Mhmm.").
   Training on the transcript as delivered would tell the model where they
   go. `prep_open_yap.py` therefore removes them from the text and keeps
   their positions in `answer_key.jsonl`, for scoring only.

## Proposed first runs (one change at a time)

- [~] 0. Full download and token-type count over all parts. **Skipped**
      (Stephen, 2026-12-12). Left open by skipping: whether laughs, coughs or
      breaths are marked anywhere (open point 2; matters when the fast code
      starts, not for the slow code), and whether our copy matches the
      checksums (open point 1). Each part downloaded later is still checked.
- [x] 1. Control: fine-tune plain F5-TTS on a small slice (about 10 hours of
      clips, one part of 79), nothing added. Check the baseline score has not
      collapsed and listen: does it start producing fillers by itself?
      Ran 2026-12-12, result below. Stephen listened: a slight shift toward
      conversation, not a clear one.
- [ ] 2. Add the slow code (one per clip) and fine-tune on the same slice.
- [ ] 3. Gate: same text and voice sample, swap the slow code. Does the feel
      change? If yes, go to the fast code. If no, fix or shrink the question.

## Step 1 result (2026-12-12)

What ran: `scripts/finetune_frozen.py`, train set `step_path`, on part-0001
from our own bucket. One rented RTX 3090, F5-TTS at commit 600e5fd.

| Setting | Value |
| --- | --- |
| Training data | 19 conversations, 5,336 clips, 11.50 h, 31 speakers |
| Held out | `conv_b78b7eeb819e`, `conv_fbc08ed87ede`: 452 clips, 1.16 h, 4 speakers, none in training. Saved in `splits/stage4_part0001.json` |
| Trained layers | step embedding, adaptive norm in all 22 blocks, final norm: 142.0M of 337.1M (42%) |
| Run | 20 passes = 8,520 updates, learning rate 1e-5, 200 warm-up updates, 9,600 frames per batch, 81 minutes |
| Exact settings | `results/stage4_step1/config.json` |

Check A, word errors on the same 200 LibriSpeech-PC utterances as the
baseline (lower is better):

| Checkpoint (updates) | Word error rate | Voice match (SIM-o) |
| --- | --- | --- |
| Before fine-tuning | 2.27% (2.26% on 2026-11-25) | 0.675 (0.675 on 2026-11-25) |
| 1,704 | 2.42% | 0.678 |
| 3,408 | 2.48% | 0.673 |
| 5,112 | 2.61% | 0.670 |
| 6,816 | 2.52% | 0.667 |
| 8,520 (final) | 2.48% | 0.667 |

Not collapsed. Word errors are a little worse at every checkpoint, by 0.15
to 0.34 points, and voice match drifts down by 0.008 over the run. One seed
and 200 utterances, so the sizes are rough.

The speaker model behind voice match came from a Hugging Face copy, because
Google Drive refused the download all session. The copy gives the released
model 0.675, the same as the Google Drive file did on 2026-11-25.

Check B, fillers per minute in 279 held-out scripts that contain no fillers
(about 41 minutes of audio per model):

| Audio | Fillers counted | Per minute |
| --- | --- | --- |
| Real held-out speech, same 279 clips | 42 | 1.06 |
| Original F5-TTS | 10 | 0.24 |
| Fine-tuned (8,520 updates) | 10 | 0.24 |

No change. The two models' fillers fall in different clips (only 2 shared),
so the equal totals are a coincidence, not the same audio. Speaking rate did
not move either (2.92 and 2.93 words per second; real speech 3.11).

How fillers were counted: faster-whisper large-v3 transcribed each clip with
a prompt that shows fillers written out, then whole-word matches of "uh",
"um", "hmm", "mhmm", "uh-huh" and similar were counted
(`scripts/check_b.py`). **This count is not checked by ear.** On the real
clips the recogniser found fillers in 29 clips and the dataset marks them in
9 (8 in common). Either the dataset under-marks or the recogniser
over-reports; listening to `counted_fillers/` settles it.

Other measurements:

- Training loss barely moved: mean 0.689 in the first pass, 0.66 to 0.69
  after, with no clear trend (`results/stage4_step1/loss.csv`).
- The trained layers moved by 3.5% (relative size of the change). No frozen
  weight changed at all.

What it means: the model was not damaged, and nothing measured shows it
moving toward conversation. That fits the known risk of this train set (its
layers act the same on every frame), but it could also be too small a
learning rate or too short a run. Listening comes first: if the fine-tuned
clips sound the same as the original, widen the train set or raise the
learning rate and rerun step 1 before step 2.

Listening (Stephen, 2026-12-12):

- Original against fine-tuned: somewhere between "the same" and "more
  conversational, same words". A slight shift, not a clear one.
- Two real clips the recogniser flagged and the dataset did not mark
  (`conv_fbc08ed87ede_a_0024`, `conv_b78b7eeb819e_a_0022`): both contain a
  filler. So the dataset's filler marks miss real fillers, at least
  sometimes. Two clips only.
- Model clips where the recogniser counted a filler: the fillers are real.
  So the original F5-TTS already adds a filler now and then with none in the
  script, and fine-tuning did not change how often.

To listen (on the Mac, not in git): `data/step1_control/step1_listen/`.
`first20/` holds the same 20 scripts as `real/`, `original_f5/` and
`fine_tuned/`, plus the four voice samples. `counted_fillers/` holds every
clip where the recogniser counted a filler.

## Step 1b result (2026-12-12): same run, learning rate 5e-5

One thing changed from step 1: learning rate 1e-5 to 5e-5. Same layers
(`step_path`), data, split, 20 passes, seed, F5-TTS commit. Run name
`step1b_lr5e5`. Files: `results/stage4_step1b/`.

| | Before | Step 1 (1e-5) | Step 1b (5e-5) |
|---|---|---|---|
| Trained layers moved | 0 | 3.5% | 9.2% |
| Word errors, 200 utterances | 2.27% | 2.48% | 2.59% (2.33% to 2.66% over five checkpoints) |
| Voice match | 0.675 | 0.667 | 0.664 |
| Fillers per minute, 279 held-out scripts | 0.24 | 0.24 | 0.24 |
| Clips with a counted filler | 10 | 10 | 10 |
| Words per second | 2.92 | 2.93 | 2.93 |
| Mean loss per pass | | 0.66 to 0.69 | 0.66 to 0.68 |

Check A at updates 1,704 to 8,520: word errors 2.36, 2.66, 2.33, 2.45,
2.59%; voice match 0.675, 0.667, 0.666, 0.664, 0.664. Frozen weights changed
by exactly zero; averaging counter read 8,520.

Reading:

- The model is still intact, and it moved 2.6 times further than in step 1.
- The filler count did not move at all. The three models put their 10
  fillers in mostly different clips (step 1b shares 2 clips with the
  original, 4 with step 1, 1 with both), and only 74 of 279 transcripts are
  identical to the original's, so the outputs do differ. The total is the
  same by coincidence or because something holds it there.
- Something does hold speaking rate there: F5-TTS fixes each clip's length
  before it generates, from the voice sample's length and the two texts'
  character counts (`utils_infer.py` line 498). All three models produced
  2,459 s for the 279 scripts. So words per second cannot change in this
  test, and an added filler has to steal time from the scripted words. That
  limits how many fillers any fine-tune can add under this check. Read in
  the code, and matches the equal totals; not tested by changing the length.
- Not yet listened to. Clips: `first20/fine_tuned_lr5e5/` and
  `counted_fillers/fine_tuned_lr5e5/` under
  `data/step1_control/step1_listen/`.

## Real-length test (2026-12-13): Check B with each clip at the real clip's length

No training. `check_b.py gen --real-length` gives each generated clip the
real clip's duration instead of the length F5-TTS works out from character
counts. Same 279 scripts, voice samples, seed and counting. Files:
`results/stage4_real_length/`.

| | Real speech | Original | Step 1 (1e-5) | Step 1b (5e-5) |
|---|---|---|---|---|
| Fillers, default length | 42 | 10 | 10 | 10 |
| Fillers, real length | 42 | 18 | 15 | 19 |
| Clips with a filler, real length | 29 | 10 | 12 | 17 |
| Of those, clips where the real clip has one too | | 2 | 1 | 5 |
| Words per second, real length | 3.11 | 3.02 | 3.03 | 3.04 |

Reading:

- Length matters: every model makes more fillers (10 to 15-19) once clips
  have the real length. The default length rule was hiding some.
- Fine-tuning still shows no clear gain: 18, 15, 19 are within what chance
  could give at these small counts. One seed each.
- A hint, no more: step 1b spreads its fillers over more clips (17 against
  10) and 5 of them are clips where the real speaker also used one (chance
  would give about 2). Too few to claim.
- All models are still under half of real speech (42).
- The guess that fillers need spare time was only partly right. Real fillers
  sit mostly in clips that are shorter than the default length (22 of 42 in
  the tightest third), not in the roomy ones.
- Not listened to. Clips on the Mac:
  `data/step1_control/real_length_listen/` (`first20/` and
  `counted_fillers/`, three models each).

From here on, Check B should use real length: it removes one way the test
differs from real speech.

## Rules that apply here

- Audio, clips, links files and checkpoints stay out of git (`data/`,
  `external/` and `ckpts/` are ignored).
- Never feed `answer_key.jsonl` or filler tokens to a model.
- No voice clones identifiable as an Open Yap speaker in anything shared.
- Rent, test download speed, run, copy results back, destroy the machine.
