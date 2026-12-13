# Research log

One entry per working session. Change one thing at a time.

Template:

```
## YYYY-MM-DD
Ran:
Result:
Think:
Next:
```

---

## 2026-11-24
Ran: literature review; Undermind deep search (141 papers ranked) for "has this
been done"; full-PDF extraction on the ten core papers.
Result: full combination not found. The two-speed code already exists
(Hono 2020, HiMuV-TTS 2022) on older models and read speech. No paper checks
whether a single breath or laugh lands at a sensible moment.
Think: contribution = known design + modern flow-matching model +
conversational data + placement scoring. The scoring is the strongest piece.
Spot-checked three numbers by hand (Capacitron Table B.2, NonverbalTTS Table 8,
dGSLM Table 3): all matched.
Next: stage 3. Request Open Yap 1K access, get F5-TTS generating audio,
reproduce one number from the F5-TTS paper.

## 2026-11-25
Ran: on the Mac (Apple M4 Pro, 24 GB, no NVIDIA GPU, conda 25.5.1):
`scripts/setup_env.sh` and `scripts/smoke_test.sh`, F5-TTS at commit 600e5fd.
Read (not ran) the F5-TTS evaluation guide and code. Listed the files in the
Hugging Face repo `SWivid/F5-TTS`.
Result: setup works after one fix (the script now picks the PyTorch build from
the hardware: CUDA build on NVIDIA, default build on a Mac). Smoke test made a
15 s clip with F5TTS_v1_Base at `external/F5-TTS/tests/infer_cli_basic.wav`;
not listened to yet. No Small (158M) checkpoint is published, only Base
models. No word error rate or SIM-o number yet: the evaluation code is
hard-wired to CUDA, so it cannot run on the Mac.
Think: the baseline number needs a rented GPU (vast.ai). Wrote
`scripts/run_eval.sh` for that; it is syntax-checked only. The CUDA branch of
`setup_env.sh` is also untested. Stage 3 is not passed.
Next: set up vast.ai (account, API key, budget), rent one 24 GB GPU, run
setup, smoke test, then `run_eval.sh subset` and, if sane, `full`. Listen to
the clip. Send the Open Yap 1K access request.

## 2026-11-25 (later): baseline reproduced
Ran: on a rented vast.ai RTX 3090 (24 GB, CUDA 12.8 build of PyTorch 2.8.0):
`setup_env.sh`, `smoke_test.sh`, then `run_eval.sh subset` and
`run_eval.sh full`. LibriSpeech-PC test-clean, `F5TTS_v1_Base`, 32 steps,
seed 0, F5-TTS commit 600e5fd.
Result:
- fixed subset of 200 utterances: word error rate 2.26%, SIM-o 0.675;
- full test set, 1127 utterances: word error rate 2.13%, SIM-o 0.674.
Targets: 2.42% / 0.66 (paper) and about 2.0% / 0.68 (newer checkpoint).
Generating the full set took 19 minutes. Total vast.ai cost about $0.75.
Problems fixed in `run_eval.sh` along the way: the speech recogniser's pinned
audio library would not build (installed without its pins); the eval code
wants the model file under `ckpts/` (linked from the download cache); the
recogniser could not find the GPU library cuDNN (path added). The first
rented machine could not download from Hugging Face and was replaced.
Think: the setup is right. Both numbers sit between the two target pairs.
One seed only (the F5-TTS repo script uses three), so the last digit can
wobble. The scoring pipeline (recogniser plus speaker model) now works and
can be reused for our own models.
Not done: nobody has listened to the smoke-test clip yet; F5-TTS is still
the upstream repo, not a fork; Open Yap 1K access is granted but the data
(148 GiB) is not downloaded because the Mac has only about 90 GiB free.
Next: Stephen listens to the clip. Fork F5-TTS. Decide where Open Yap lives.
Then stage 4.

## 2026-11-27
Ran: forked SWivid/F5-TTS to stephenqiao1/F5-TTS. Pointed `external/F5-TTS`
at the fork (`origin` = fork, `upstream` = SWivid) and made `setup_env.sh`
clone the fork by default. Nothing was re-run.
Result: fork exists. The local checkout stays at 600e5fd, the commit the
baseline was reproduced on; the fork's main is 7 commits ahead of that.
Think: stay on 600e5fd for now. If we move to newer upstream code, rerun
`run_eval.sh` first so the baseline still holds.
Next: Stephen listens to the clip. Decide where Open Yap lives. Then stage 4.

## 2026-11-27 (later): getting ready for stage 4
Ran: on the Mac only. Downloaded the Open Yap index files and one part of 79
(2 GiB, 21 conversations), checksums OK, and inspected it. Wrote and tested
`scripts/fetch_open_yap.sh` (download with temporary links, no AWS keys on
the rented machine) and `scripts/prep_open_yap.py` (cut conversations into
clips, fillers removed from the text). Ran F5-TTS's `prepare_csv_wavs.py` on
the clips from 2 conversations.
Result:
- delivery: 1,602 conversations, 1,000.2 h, 148 GiB; the provider deletes it
  on 26 December 2026;
- token types in the part inspected: 159,851 `word`, 1,405 `filler`, nothing
  else. No laugh, cough, noise or breath marks;
- fillers appear in the plain transcript text;
- clip cutting on 21 conversations: 5,788 clips, 12.7 h kept out of 31.9 h
  of track time (mean 7.9 s); most dropped pieces are under 3 s;
- F5-TTS data preparation accepted 764 clips (1.81 h).
Think: the answer key is thinner than the dataset page suggests. If the other
parts match, placement scoring works for fillers out of the box, and laughs
and breaths need our own detector or leave the question. This touches the
paper's strongest claim, so settle it early. One part is 1.3% of the data,
so do not conclude yet. Dropping pieces under 3 s also drops most short
replies ("Yeah.", "Mhmm."); fine for a first run, revisit later.
Decided: no kept disk on vast.ai; download again each session.
Not tested: either new script on a rented machine or on the full set;
fine-tuning.
Next: decide what to do about the 26 December deletion. Then stage 4 step 0
in `docs/stage4.md`: full download, count token types over all parts.

## 2026-12-12
Ran: on the Mac, read-only AWS listing commands. Compared our bucket
`subtext-openyap-asd` with the provider's delivery.
Result: a private copy of Open Yap 1K exists (copied 2026-11-27, not logged
then). 81 files, 148.4 GiB, every name and size matches the provider's list,
including `SHA256SUMS` and `_COMPLETE`. Public access is blocked. Standard
storage, about $3.40 a month.
Think: the 26 December deletion is no longer a threat to the data, as long as
the copy is intact. Sizes matching is strong but not proof.
Not tested: file contents against `SHA256SUMS`; `fetch_open_yap.sh` pointed
at our bucket.
Next: stage 4 step 0 from our bucket before 26 December (the download checks
the checksums). Confirm the Data Use Agreement allows keeping a copy.

## 2026-12-12 (later): baseline folder
Ran: wrote `baseline/run.sh` (chains speed check, `setup_env.sh`,
`smoke_test.sh`, `run_eval.sh`) and `baseline/README.md`. Ran
`bash baseline/run.sh subset` on the Mac.
Result: Hugging Face speed about 8 MB/s, setup OK, test clip generated, clean
stop before scoring (no NVIDIA GPU). 72 seconds.
Not tested: `run.sh` on a rented machine (conda install, scoring, copying
summaries). No new baseline number; 2.13% / 0.674 from 2026-11-25 stands.
Next: unchanged. Stage 4 step 0 from our bucket before 26 December.

## 2026-12-12 (later): step 0 skipped
Decided (Stephen): skip stage 4 step 0, the full download and token-type
count. Nothing ran.
Think: step 1 needs about 10 hours of clips, which is one part (2 GiB), so
the full 148 GiB is not needed yet. Left open: whether laughs or breaths are
marked anywhere, and whether our S3 copy matches the checksums. After
26 December a bad file can no longer be re-copied from the provider.
Next: stage 4 step 1, control fine-tune of plain F5-TTS on one part.

## 2026-12-12 (later): stage 4 step 1, control fine-tune
Ran: on a rented vast.ai RTX 3090 (Estonia, $0.26 an hour), F5-TTS at
600e5fd. `baseline/run.sh subset` (setup and test clip ran; scoring stopped,
see below), `fetch_open_yap.sh` for part-0001 from our own bucket,
`prep_open_yap.py`, `split_open_yap.py`, F5-TTS's `prepare_csv_wavs.py`,
`finetune_frozen.py` (train set `step_path`, 20 passes, 8,520 updates, 81
minutes), `run_eval.sh subset` with word errors only on the released model
and on five checkpoints, `check_b.py` on real speech, the original model and
the fine-tuned model.
Result:
- data: part-0001 passed its checksum from our bucket. 5,788 clips, 12.66 h.
  Train 5,336 clips / 11.50 h / 31 speakers; held out 452 clips / 1.16 h /
  4 speakers, none shared.
- Check A, word errors on the 200-utterance subset: 2.27% before; 2.42%,
  2.48%, 2.61%, 2.52%, 2.48% at updates 1,704 to 8,520. Voice match not
  scored.
- Check B, fillers per minute over 279 held-out scripts: real speech 1.06,
  original F5-TTS 0.24, fine-tuned 0.24. Counted by a speech recogniser, not
  by ear.
- training loss flat (0.689 first pass, 0.66 to 0.69 after). Trained layers
  moved 3.5%; frozen weights moved 0.
Problems along the way:
- the first machine (California) downloaded at 1 to 2 MB/s; destroyed within
  minutes and replaced.
- `setup_env.sh` cloned the fork's newest code (e37d184), not the pinned
  600e5fd. Caught from the saved settings two minutes into training; switched
  to 600e5fd, redid data preparation, restarted. Setup now pins the commit.
- Google Drive refused the speaker-model download (quota) from the machine
  and from the Mac, so no voice-match score. Two Hugging Face copies with the
  same fingerprint exist; not used, pending Stephen's decision.
- the released checkpoint marks its averaged weights as 1,250,000 updates
  old, so a short fine-tune would barely move them. `finetune_frozen.py`
  resets that counter. This differs from F5-TTS's own fine-tune script.
Think: not damaged, and no measured movement toward conversation. Either the
train set is too narrow (its layers act the same on every frame) or the
learning rate or run length is too small. The filler counter disagrees with
the dataset's marks on real speech (29 clips against 9), so its numbers need
an ear check before they are trusted. The held-out speakers rarely use
fillers by the dataset's marks (24 in 69 minutes), which makes this check
weak even when it works.
Not done: voice match; listening (Stephen); no second seed.
Next: Stephen listens to `data/step1_control/step1_listen/`. Then decide:
widen the train set or raise the learning rate, and rerun step 1 before
step 2.

## 2026-12-12 (later): voice match for step 1
Ran: on the same rented machine, `run_eval.sh subset` with voice match only,
on the released model and the five checkpoints, reusing the clips already
generated. Speaker model from the Hugging Face copy (Stephen approved).
Result: 0.675 before; 0.678, 0.673, 0.670, 0.667, 0.667 at updates 1,704 to
8,520. The released model's 0.675 equals the 2026-11-25 score, so the copy
behaves like the original file.
Think: a small steady drift down, alongside the small rise in word errors.
Not a collapse. Step 1's picture is unchanged: intact, no measured movement
toward conversation.
Next: unchanged. Stephen listens, then decide how to rerun step 1.

## 2026-12-12 (later): Stephen listened to step 1
Ran: nothing. Stephen listened to `first20/` and to clips from
`counted_fillers/`.
Result:
- original against fine-tuned: between "the same" and "more conversational,
  same words";
- two real clips flagged by the recogniser but unmarked in the dataset both
  contain a filler;
- the fillers the recogniser counted in model clips are real.
Think: the control moved the model a little, which fits a learning rate
that was too low more than layers that cannot move it. The original F5-TTS
already produces some fillers by itself (about 0.24 a minute by the
recogniser). The dataset's filler marks under-count, so the "hidden answer
key" is weaker than assumed; the recogniser's count may be the better
reference, but only a handful of clips have been checked by ear.
Next: decide between a second control run at a higher learning rate (same
layers) and going straight to step 2.

## 2026-12-12 (late): step 1b, control at learning rate 5e-5
Ran: on the same rented RTX 3090, `finetune_frozen.py` with one change from
step 1 (learning rate 5e-5, was 1e-5), run `step1b_lr5e5`, 8,520 updates.
Then Check A (word errors and voice match) at five checkpoints and Check B
(279 held-out scripts) on the last. Check A result folders were labelled
51704 to 58520 so they could not reuse step 1's clips.
Result: trained layers moved 9.2% (step 1: 3.5%). Word errors 2.59% at the
end (2.33% to 2.66% on the way), voice match 0.664. Fillers 10 in 41 min,
0.24 a minute, the same as the original and step 1. Words per second 2.93.
Loss flat. Small files in `results/stage4_step1b/`; clips and the trained
layers on the Mac under `data/step1_control/`.
Think: a higher learning rate moves the weights but not the filler count.
Found while checking why speaking rate never changes: F5-TTS sets each
clip's length from character counts before generating, so all three models
made exactly 2,459 s of audio. The check as built leaves little room for
extra fillers or a different pace. Check B may be measuring the length rule
more than the model.
Next: Stephen listens to the 5e-5 clips. Then decide: step 2, or first
change Check B so length is not fixed by the script (for example give each
clip the real clip's length).

## 2026-12-13: real-length test for Check B
Ran: added `--real-length` to `check_b.py gen` (each clip gets the real
clip's duration). Tested on 4 clips (lengths match to 0.02 s), then all 279
held-out scripts for the original model, step 1 and step 1b, and counted
fillers as before. No training.
Result: fillers 18 / 15 / 19 (was 10 / 10 / 10 at the default length); real
speech 42. Clips with a filler 10 / 12 / 17. Overlap with real filler clips
2 / 1 / 5. Words per second about 3.03 (real 3.11).
Think: the default length rule was hiding some fillers, so Check B should
use real length from now on. Fine-tuning still shows no clear effect on the
count; step 1b's wider spread and overlap with real clips is a hint only.
My guess that fillers need spare time was partly wrong: real fillers sit
mostly in clips shorter than the default length.
Next: Stephen listens to the 5e-5 clips and the real-length clips. Then
step 2 (slow code) with Check B at real length; which learning rate to
carry into step 2 is Stephen's call.
