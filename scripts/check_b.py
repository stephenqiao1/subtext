#!/usr/bin/env python
"""Check B: does a model put fillers ("um", "uh") into speech whose script has none?

Three steps, each its own sub-command (inside the subtext env):

    # 1. Choose voice samples and scripts from the held-out clips.
    python scripts/check_b.py pick --test-dir <prepared>/test --out <work>/items.json --per-speaker 60

    # 2. Generate the same scripts with a model. No --ckpt means the released F5-TTS.
    python scripts/check_b.py gen --items <work>/items.json --out <work>/gen_base
    python scripts/check_b.py gen --items <work>/items.json --out <work>/gen_step1 --ckpt .../model_last.pt

    # 3. Count fillers per minute with a speech recogniser.
    python scripts/check_b.py count --items <work>/items.json --real --out <work>/count_real.json
    python scripts/check_b.py count --items <work>/items.json --wavs <work>/gen_base --out <work>/count_base.json

What the model sees: a voice sample with its filler-free script, and a
filler-free script to speak. The answer key is used in two places only, both
outside the model: to choose voice samples that contain no marked filler, and
to compare the recogniser's count with the dataset's own marks.

How fillers are counted: faster-whisper large-v3 transcribes each clip with
a prompt that shows fillers written out, then whole-word matches of the lists
below are counted. Speech recognisers often leave fillers out, so the count
on real speech is reported next to the dataset's marks for the same clips.
"""

import argparse
import json
import random
import re
from pathlib import Path

HESITATIONS = r"u+h+|u+m+|u+h+m+|e+r+m*|a+h+m+|h+m+"
BACKCHANNELS = r"m+-?h+m+|mm+|uh-huh|uh-uh|mm-mm|mm-hmm|huh"
RE_HES = re.compile(rf"(?<![\w-])(?:{HESITATIONS})(?![\w-])", re.I)
RE_BACK = re.compile(rf"(?<![\w-])(?:{BACKCHANNELS})(?![\w-])", re.I)
ASR_PROMPT = "Um, so, uh, I was, uhm, thinking. Mhmm. Uh-huh. Hmm, yeah, er, I mean, uh, okay."


def count_fillers(text):
    back = len(RE_BACK.findall(text))
    hes = len(RE_HES.findall(RE_BACK.sub(" ", text)))
    return hes, back


def cmd_pick(args):
    test = Path(args.test_dir)
    segs = [json.loads(line) for line in open(test / "segments.jsonl")]
    keys = {}
    for line in open(test / "answer_key.jsonl"):
        k = json.loads(line)
        keys[k["clip"]] = k
    wav_dir = test.parent / "wavs"
    rng = random.Random(args.seed)
    by_spk = {}
    for s in segs:
        by_spk.setdefault((s["conversation"], s["track"]), []).append(s)
    items = []
    for spk in sorted(by_spk):
        clips = by_spk[spk]
        dur = lambda s: s["end"] - s["start"]
        # Voice sample: 5 to 10 s, at least 8 words, no marked filler, so its script matches its audio.
        refs = [s for s in clips if 5 <= dur(s) <= 10 and len(s["text"].split()) >= 8 and not keys[s["clip"]]["events"]]
        if not refs:
            print(f"no usable voice sample for {spk}, skipped")
            continue
        ref = refs[0]
        pool = [s for s in clips if s["clip"] != ref["clip"] and 4 <= dur(s) <= 15 and len(s["text"].split()) >= 6]
        rng.shuffle(pool)
        for s in pool[: args.per_speaker]:
            items.append(
                {
                    "id": s["clip"],
                    "speaker": f"{spk[0]}_{spk[1]}",
                    "ref_wav": str(wav_dir / f"{ref['clip']}.wav"),
                    "ref_text": ref["text"],
                    "gen_text": s["text"],
                    "real_wav": str(wav_dir / f"{s['clip']}.wav"),
                    "real_sec": round(dur(s), 3),
                    "key_fillers": len(keys[s["clip"]]["events"]),
                }
            )
    # Put a spread of speakers first, so "the first 20" is a fair listening set.
    order, queues = [], {}
    for it in items:
        queues.setdefault(it["speaker"], []).append(it)
    while any(queues.values()):
        for spk in sorted(queues):
            if queues[spk]:
                order.append(queues[spk].pop(0))
    json.dump(order, open(args.out, "w"), indent=1)
    with_filler_text = sum(1 for it in order if sum(count_fillers(it["gen_text"])) > 0)
    print(f"{len(order)} scripts from {len(queues)} held-out speakers -> {args.out}")
    print(f"scripts whose text still contains a filler-like word: {with_filler_text}")


def cmd_gen(args):
    import soundfile as sf
    from f5_tts.api import F5TTS
    from f5_tts.infer.utils_infer import preprocess_ref_audio_text

    items = json.load(open(args.items))[: args.limit] if args.limit else json.load(open(args.items))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tts = F5TTS(model="F5TTS_v1_Base", ckpt_file=args.ckpt or "")
    quiet = lambda *a, **k: None
    for i, it in enumerate(items):
        dst = out / f"{it['id']}.wav"
        if dst.exists():
            continue
        fix = None
        if args.real_length:
            # F5-TTS otherwise sets the clip length from character counts. Give it the real
            # clip's length instead: voice sample (as F5-TTS trims it) plus the real duration.
            ref_file, _ = preprocess_ref_audio_text(it["ref_wav"], it["ref_text"], show_info=quiet)
            fix = sf.info(ref_file).duration + it["real_sec"]
        wav, sr, _ = tts.infer(
            it["ref_wav"], it["ref_text"], it["gen_text"], show_info=quiet, progress=None, seed=args.seed, fix_duration=fix
        )
        sf.write(dst, wav, sr)
        if (i + 1) % 25 == 0:
            print(f"{i + 1}/{len(items)}", flush=True)
    print(f"{len(items)} clips in {out}")


def cmd_count(args):
    import soundfile as sf
    from faster_whisper import WhisperModel

    items = json.load(open(args.items))[: args.limit] if args.limit else json.load(open(args.items))
    asr = WhisperModel("large-v3", device="cuda", compute_type="float16")
    rows, sec, hes, back, key = [], 0.0, 0, 0, 0
    for it in items:
        wav = it["real_wav"] if args.real else str(Path(args.wavs) / f"{it['id']}.wav")
        segments, _ = asr.transcribe(
            wav, language="en", beam_size=5, initial_prompt=ASR_PROMPT, condition_on_previous_text=False
        )
        text = " ".join(s.text.strip() for s in segments)
        h, b = count_fillers(text)
        d = sf.info(wav).duration
        rows.append({"id": it["id"], "sec": round(d, 2), "hesitations": h, "backchannels": b, "asr_text": text})
        sec, hes, back, key = sec + d, hes + h, back + b, key + it["key_fillers"]
    minutes = sec / 60
    summary = {
        "what": "real held-out speech" if args.real else str(args.wavs),
        "clips": len(rows),
        "minutes": round(minutes, 2),
        "hesitations": hes,
        "backchannels": back,
        "fillers_per_minute": round((hes + back) / minutes, 3),
        "hesitations_per_minute": round(hes / minutes, 3),
        "counted_by": "faster-whisper large-v3 with a filler-showing prompt, whole-word match",
    }
    if args.real:
        summary["dataset_marks"] = key
        summary["dataset_marks_per_minute"] = round(key / minutes, 3)
    print(json.dumps(summary, indent=1))
    json.dump(summary, open(args.out, "w"), indent=1)
    # Per-clip transcripts hold dataset text: they stay next to the audio, never in git.
    json.dump(rows, open(str(args.out).replace(".json", "_clips.json"), "w"), indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("--test-dir", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--per-speaker", type=int, default=60)
    p.add_argument("--seed", type=int, default=0)
    p = sub.add_parser("gen")
    p.add_argument("--items", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--ckpt", default=None)
    p.add_argument("--real-length", action="store_true", help="make each clip as long as the real clip")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--seed", type=int, default=0)
    p = sub.add_parser("count")
    p.add_argument("--items", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--wavs", default=None)
    p.add_argument("--real", action="store_true")
    p.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    {"pick": cmd_pick, "gen": cmd_gen, "count": cmd_count}[args.cmd](args)


if __name__ == "__main__":
    main()
