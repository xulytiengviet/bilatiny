from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from .codec import codec
from .dataset import build_action_seed_jsonl, build_jsonl
from .size import size_budget


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="bilatiny",
        description="Tiny local action-translation model with an audit-safe CVNSS4.0 codec",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    convert = sub.add_parser("convert")
    convert.add_argument("text")
    convert.add_argument("--from", dest="source", choices=["cqn", "cvn", "cvss"], default="cqn")

    sub.add_parser("audit")
    sub.add_parser("self-test")
    sub.add_parser("size")

    data = sub.add_parser("make-data", help="Build the CVNSS4.0 tool-calling dataset from a Vietnamese corpus")
    data.add_argument("--input", required=True)
    data.add_argument("--out", default="data/cvnss_train.jsonl")

    action_data = sub.add_parser("make-action-data", help="Write the auditable action-calling seed dataset")
    action_data.add_argument("--out", default="data/action_seed.jsonl")
    action_data.add_argument("--seed", type=int, default=0)

    tune = sub.add_parser("finetune")
    tune.add_argument("jsonl")
    tune.add_argument("--epochs", type=int, default=12)
    tune.add_argument("--rank", type=int, default=16)
    tune.add_argument("--alpha", type=float, default=32)
    tune.add_argument("--out", default="checkpoints/bilatiny_lora.pkl")

    build = sub.add_parser("build")
    build.add_argument("--checkpoint", default="checkpoints/needle2.pkl")
    build.add_argument("--lora", default="checkpoints/bilatiny_lora.pkl")
    build.add_argument("--out", default="dist/bilatiny-14m.cact")
    build.add_argument("--bits", choices=["2", "4"], default=None)

    run = sub.add_parser("run", help="Run the standardized safe loop with the built-in CVNSS4.0 tools")
    run.add_argument("prompt")
    run.add_argument("--weights", default=None)
    run.add_argument("--max-iterations", type=int, default=8)
    run.add_argument("--min-confidence", type=float, default=0.55)

    args = parser.parse_args()

    if args.cmd == "convert":
        print(json.dumps(codec.convert(args.text, args.source), ensure_ascii=False, indent=2))
    elif args.cmd == "audit":
        print(json.dumps(codec.audit(), ensure_ascii=False, indent=2))
    elif args.cmd == "self-test":
        result = codec.self_test()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(0 if result["ok"] else 1)
    elif args.cmd == "size":
        print(json.dumps(size_budget(), indent=2))
    elif args.cmd == "make-data":
        lines = Path(args.input).read_text(encoding="utf-8").splitlines()
        print(json.dumps(build_jsonl(lines, args.out), ensure_ascii=False, indent=2))
    elif args.cmd == "make-action-data":
        print(json.dumps(build_action_seed_jsonl(args.out, seed=args.seed), ensure_ascii=False, indent=2))
    elif args.cmd == "finetune":
        raise SystemExit(subprocess.call([
            "needle", "finetune", args.jsonl,
            "--epochs", str(args.epochs),
            "--lora-rank", str(args.rank),
            "--lora-alpha", str(args.alpha),
            "--out", args.out,
        ]))
    elif args.cmd == "build":
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        command = ["needle", "build", args.checkpoint, "--lora", args.lora, "--out", args.out]
        if args.bits:
            command += ["--bits", args.bits]
        raise SystemExit(subprocess.call(command))
    elif args.cmd == "run":
        from .neural import NeuralCVNSSCodec
        agent = NeuralCVNSSCodec(weights=args.weights, min_confidence=args.min_confidence)
        result = agent.run(args.prompt, max_iterations=args.max_iterations)
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
