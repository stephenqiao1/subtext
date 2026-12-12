#!/usr/bin/env python
"""Fine-tunes F5TTS_v1_Base with only some layers allowed to change.

Usage (inside the subtext env, on a machine with an NVIDIA GPU):
    python scripts/finetune_frozen.py --dataset-name openyap_p0001 --run-name step1_control \
        --train-set step_path --epochs 10 --save-per-updates 800

    python scripts/finetune_frozen.py --dataset-name openyap_p0001 --count-only   # just print the counts

--dataset-name is the folder external/F5-TTS/data/<name>_pinyin made by
F5-TTS's prepare_csv_wavs.py. Checkpoints and a copy of the exact settings
(config.json) go to external/F5-TTS/ckpts/<run-name>/.

Which layers train (--train-set):
    step_path       step embedding + the adaptive norm in every block + the final
                    norm. These are the layers that read the step signal.
    step_path_attn  the above plus the attention layers in every block.
    all             everything (what F5-TTS's own finetune_cli.py does).

Two things differ from F5-TTS's finetune_cli.py, on purpose:
  1. Freezing. finetune_cli.py trains every parameter.
  2. The averaged weights start fresh. F5-TTS keeps a running average of the
     weights (EMA) and it is the average that gets evaluated. The released
     checkpoint says the average is 1,250,000 updates old, which makes it move
     by about 0.01% per update: a short run would barely change it. Here the
     counter is set back to 0 so the average follows the run.
The F5-TTS code itself is not modified.
"""

import argparse
import json
import random
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F5_DIR = ROOT / "external" / "F5-TTS"
PRETRAINED = "hf://SWivid/F5-TTS/F5TTS_v1_Base/model_1250000.safetensors"

TRAIN_SETS = {
    "step_path": lambda n: n.startswith(("transformer.time_embed.", "transformer.norm_out.")) or ".attn_norm." in n,
    "step_path_attn": lambda n: n.startswith(("transformer.time_embed.", "transformer.norm_out."))
    or ".attn_norm." in n
    or ".attn." in n,
    "all": lambda n: True,
}


def git_rev(path):
    try:
        return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset-name", required=True)
    ap.add_argument("--run-name", default="run")
    ap.add_argument("--train-set", choices=sorted(TRAIN_SETS), default="step_path")
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--learning-rate", type=float, default=1e-5)
    ap.add_argument("--warmup-updates", type=int, default=200)
    ap.add_argument("--batch-frames", type=int, default=9600, help="audio frames per batch (one frame is about 11 ms)")
    ap.add_argument("--max-samples", type=int, default=32, help="most clips in one batch")
    ap.add_argument("--save-per-updates", type=int, default=800)
    ap.add_argument("--max-grad-norm", type=float, default=1.0)
    ap.add_argument("--num-workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--count-only", action="store_true", help="print parameter counts and stop")
    args = ap.parse_args()

    import torch
    from cached_path import cached_path
    from f5_tts.model import CFM, DiT, Trainer
    from f5_tts.model.dataset import load_dataset
    from f5_tts.model.utils import get_tokenizer

    random.seed(args.seed)
    torch.manual_seed(args.seed)

    mel_spec_kwargs = dict(
        n_fft=1024, hop_length=256, win_length=1024, n_mel_channels=100, target_sample_rate=24000, mel_spec_type="vocos"
    )
    model_cfg = dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)
    vocab_char_map, vocab_size = get_tokenizer(args.dataset_name, "pinyin")
    model = CFM(
        transformer=DiT(**model_cfg, text_num_embeds=vocab_size, mel_dim=100),
        mel_spec_kwargs=mel_spec_kwargs,
        vocab_char_map=vocab_char_map,
    )

    keep = TRAIN_SETS[args.train_set]
    trained, frozen, trained_groups = 0, 0, {}
    for name, p in model.named_parameters():
        p.requires_grad = keep(name)
        if p.requires_grad:
            trained += p.numel()
            group = "blocks.attn_norm" if ".attn_norm." in name else "blocks.attn" if ".attn." in name else name.split(".")[1]
            trained_groups[group] = trained_groups.get(group, 0) + p.numel()
        else:
            frozen += p.numel()
    total = trained + frozen
    print(f"train set '{args.train_set}': {trained / 1e6:.1f}M trained, {frozen / 1e6:.1f}M frozen ({100 * trained / total:.1f}% trained)")
    for g, n in sorted(trained_groups.items()):
        print(f"  trained: {g:20s} {n / 1e6:8.2f}M")
    if args.count_only:
        return

    ckpt_dir = F5_DIR / "ckpts" / args.run_name
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    if any(ckpt_dir.glob("model_*.pt")):
        raise SystemExit(f"{ckpt_dir} already holds checkpoints. Use a new --run-name or clear the folder.")

    # The starting weights, with the averaging counter set back to 0 (see the note at the top).
    start = ckpt_dir / "pretrained_model_1250000.safetensors"
    if not start.exists():
        from safetensors.torch import load_file, save_file

        state = load_file(str(cached_path(PRETRAINED)))
        state["step"] = torch.zeros_like(state["step"])
        save_file(state, str(start))

    config = dict(
        vars(args),
        base_checkpoint=PRETRAINED,
        ema_counter_reset=True,
        mixed_precision="fp16",
        optimizer="AdamW (F5-TTS trainer default)",
        schedule="linear warm-up, then linear decay to zero over the run (F5-TTS trainer default)",
        parameters_trained=trained,
        parameters_frozen=frozen,
        trained_groups=trained_groups,
        model_cfg=model_cfg,
        f5_tts_commit=git_rev(F5_DIR),
        subtext_commit=git_rev(ROOT),
        torch=torch.__version__,
        gpu=torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none",
        started=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    )
    json.dump(config, open(ckpt_dir / "config.json", "w"), indent=2)

    trainer = Trainer(
        model,
        args.epochs,
        args.learning_rate,
        num_warmup_updates=args.warmup_updates,
        save_per_updates=args.save_per_updates,
        keep_last_n_checkpoints=-1,
        checkpoint_path=str(ckpt_dir),
        batch_size_per_gpu=args.batch_frames,
        batch_size_type="frame",
        max_samples=args.max_samples,
        grad_accumulation_steps=1,
        max_grad_norm=args.max_grad_norm,
        logger="tensorboard",
        wandb_run_name=args.run_name,
        log_samples=False,
        last_per_updates=args.save_per_updates,
        accelerate_kwargs=dict(mixed_precision="fp16"),
    )
    train_dataset = load_dataset(args.dataset_name, "pinyin", mel_spec_kwargs=mel_spec_kwargs)
    trainer.train(train_dataset, num_workers=args.num_workers, resumable_with_seed=666)


if __name__ == "__main__":
    main()
