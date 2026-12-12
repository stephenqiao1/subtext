#!/usr/bin/env python
"""Splits prepared Open Yap clips into a training set and a held-out test set.

Usage:
    python scripts/split_open_yap.py --prepared data/open-yap-1k/prepared/part0001 \
        --test-convs conv_b78b7eeb819e conv_fbc08ed87ede --part 0001 \
        --save splits/stage4_part0001.json

    # Later runs reuse the saved split instead of naming conversations again:
    python scripts/split_open_yap.py --prepared ... --load splits/stage4_part0001.json

--prepared is the output folder of prep_open_yap.py. This writes, inside it:
    train/metadata.csv   clips from training conversations (feed to prepare_csv_wavs.py)
    test/metadata.csv    clips from the held-out conversations
    test/segments.jsonl, test/answer_key.jsonl   the same clips, for scoring only

It refuses to continue if any held-out speaker also appears in training.
The saved split holds conversation ids and counts only: no text, no speaker
ids, no audio. It is safe to keep in git.
"""

import argparse
import csv
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prepared", required=True)
    ap.add_argument("--test-convs", nargs="+")
    ap.add_argument("--part", default=None, help="which delivery part the clips came from (recorded only)")
    ap.add_argument("--save", default=None, help="write the split here")
    ap.add_argument("--load", default=None, help="reuse a split written earlier")
    args = ap.parse_args()

    prepared = Path(args.prepared)
    segs = [json.loads(line) for line in open(prepared / "segments.jsonl")]
    keys = {}
    for line in open(prepared / "answer_key.jsonl"):
        k = json.loads(line)
        keys[k["clip"]] = k
    with open(prepared / "metadata.csv", newline="") as f:
        rows = list(csv.reader(f, delimiter="|", quoting=csv.QUOTE_NONE, escapechar="\\"))[1:]
    assert len(rows) == len(segs), "metadata.csv and segments.jsonl disagree"

    if args.load:
        saved = json.load(open(args.load))
        test_convs = set(saved["test_conversations"])
        expect_train = set(saved["train_conversations"])
    elif args.test_convs:
        test_convs, expect_train = set(args.test_convs), None
    else:
        raise SystemExit("Give --test-convs or --load.")

    all_convs = {s["conversation"] for s in segs}
    missing = test_convs - all_convs
    if missing:
        raise SystemExit(f"Held-out conversations not found in {prepared}: {sorted(missing)}")
    train_convs = all_convs - test_convs
    if expect_train is not None and train_convs != expect_train:
        raise SystemExit("Training conversations differ from the saved split. Is this the same part?")

    test_spk = {s["speaker_id"] for s in segs if s["conversation"] in test_convs}
    train_spk = {s["speaker_id"] for s in segs if s["conversation"] in train_convs}
    overlap = test_spk & train_spk
    if overlap:
        raise SystemExit(f"{len(overlap)} held-out speaker(s) also appear in training. Pick other conversations.")

    stats = {}
    for name, convs in (("train", train_convs), ("test", test_convs)):
        out = prepared / name
        out.mkdir(exist_ok=True)
        n, sec = 0, 0.0
        with open(out / "metadata.csv", "w", newline="") as f_meta, open(out / "segments.jsonl", "w") as f_seg, open(
            out / "answer_key.jsonl", "w"
        ) as f_key:
            meta = csv.writer(f_meta, delimiter="|", quoting=csv.QUOTE_NONE, escapechar="\\")
            meta.writerow(["audio_file", "text"])
            for row, s in zip(rows, segs):
                if s["conversation"] not in convs:
                    continue
                meta.writerow(row)
                if name == "test":  # the answer key never sits next to training data
                    f_seg.write(json.dumps(s) + "\n")
                    f_key.write(json.dumps(keys[s["clip"]]) + "\n")
                n += 1
                sec += s["end"] - s["start"]
        if name == "train":
            (out / "segments.jsonl").unlink()
            (out / "answer_key.jsonl").unlink()
        stats[name] = {"conversations": len(convs), "clips": n, "hours": round(sec / 3600, 2)}
        print(f"{name}: {len(convs)} conversations, {n} clips, {sec / 3600:.2f} h")
    print(f"speakers: {len(train_spk)} in training, {len(test_spk)} held out, 0 shared")

    if args.save:
        Path(args.save).parent.mkdir(parents=True, exist_ok=True)
        json.dump(
            {
                "dataset": "Open Yap 1K",
                "part": args.part,
                "test_conversations": sorted(test_convs),
                "train_conversations": sorted(train_convs),
                "stats": stats,
                "rule": "no held-out speaker appears in training (checked when the split was made)",
            },
            open(args.save, "w"),
            indent=2,
        )
        print(f"split saved to {args.save}")


if __name__ == "__main__":
    main()
