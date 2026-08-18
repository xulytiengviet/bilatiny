from __future__ import annotations
import argparse, json, subprocess
from pathlib import Path
from .codec import codec
from .dataset import build_jsonl
from .size import size_budget

def main() -> None:
    p = argparse.ArgumentParser(prog="bilatiny", description="Neural CVNSS4.0 Codec for tiny edge devices")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("convert"); c.add_argument("text"); c.add_argument("--from", dest="source", choices=["cqn","cvn","cvss"], default="cqn")
    sub.add_parser("audit"); sub.add_parser("self-test"); sub.add_parser("size")
    d = sub.add_parser("make-data"); d.add_argument("--input", required=True); d.add_argument("--out", default="data/cvnss_train.jsonl")
    t = sub.add_parser("finetune"); t.add_argument("jsonl"); t.add_argument("--epochs", type=int, default=12); t.add_argument("--rank", type=int, default=16); t.add_argument("--alpha", type=float, default=32); t.add_argument("--out", default="checkpoints/bilatiny_lora.pkl")
    b = sub.add_parser("build"); b.add_argument("--checkpoint", default="checkpoints/needle2.pkl"); b.add_argument("--lora", default="checkpoints/bilatiny_lora.pkl"); b.add_argument("--out", default="dist/bilatiny-14m.cact"); b.add_argument("--bits", choices=["2","4"], default=None)
    r = sub.add_parser("run"); r.add_argument("prompt"); r.add_argument("--weights", default=None)
    args = p.parse_args()
    if args.cmd == "convert": print(json.dumps(codec.convert(args.text, args.source), ensure_ascii=False, indent=2))
    elif args.cmd == "audit": print(json.dumps(codec.audit(), ensure_ascii=False, indent=2))
    elif args.cmd == "self-test":
        result = codec.self_test(); print(json.dumps(result, ensure_ascii=False, indent=2)); raise SystemExit(0 if result["ok"] else 1)
    elif args.cmd == "size": print(json.dumps(size_budget(), indent=2))
    elif args.cmd == "make-data":
        lines = Path(args.input).read_text(encoding="utf-8").splitlines(); print(json.dumps(build_jsonl(lines, args.out), ensure_ascii=False, indent=2))
    elif args.cmd == "finetune":
        raise SystemExit(subprocess.call(["needle","finetune",args.jsonl,"--epochs",str(args.epochs),"--lora-rank",str(args.rank),"--lora-alpha",str(args.alpha),"--out",args.out]))
    elif args.cmd == "build":
        Path(args.out).parent.mkdir(parents=True, exist_ok=True); cmd=["needle","build",args.checkpoint,"--lora",args.lora,"--out",args.out]; cmd += (["--bits",args.bits] if args.bits else []); raise SystemExit(subprocess.call(cmd))
    elif args.cmd == "run":
        from .neural import NeuralCVNSSCodec
        print(json.dumps(NeuralCVNSSCodec(weights=args.weights).run(args.prompt), ensure_ascii=False, indent=2, default=str))

if __name__ == "__main__": main()
