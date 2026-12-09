"""Offline ViOri reference CLI; packs contain user-supplied vocabulary."""
import argparse
import json
from pathlib import Path
from .viori import Origami, FactorModel, Limits

def main():
    p=argparse.ArgumentParser(prog="viori")
    sub=p.add_subparsers(dest="cmd",required=True)
    f=sub.add_parser("fold");f.add_argument("corpus");f.add_argument("pack");f.add_argument("--steps",type=int,default=0)
    for cmd in ("restore","generate","stats"):
        s=sub.add_parser(cmd);s.add_argument("pack")
        if cmd!="stats":s.add_argument("text")
        if cmd=="generate":s.add_argument("--max-new",type=int,default=16)
    a=p.parse_args()
    if a.cmd=="fold":
        with open(a.corpus,encoding="utf-8") as stream: engine=Origami.fold(stream)
        if a.steps:engine.model=FactorModel.train(engine,steps=a.steps)
        Path(a.pack).write_text(json.dumps(engine.to_dict(),ensure_ascii=False,separators=(",",":")),encoding="utf-8")
        result=engine.stats()
    else:
        path=Path(a.pack)
        if path.stat().st_size>64*1024*1024: raise ValueError("pack file exceeds 64 MiB CLI limit")
        engine=Origami.from_dict(json.loads(path.read_text(encoding="utf-8")),Limits())
        result=engine.stats() if a.cmd=="stats" else engine.restore(a.text) if a.cmd=="restore" else engine.generate(a.text,a.max_new)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
