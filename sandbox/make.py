"""Create incident folders:  python -m sandbox.make [--seed 27] [--out incidents]"""
import argparse
import json
import random
import tempfile
from datetime import datetime
from pathlib import Path

from sandbox import faults
from sandbox.platform import Platform


def build(fault, seed, out):
    rng = random.Random(seed)
    # normal incidents are on Tue-Fri so that weekend volume does not hide the fault
    day = 13 if fault.__name__.startswith("quiet_sunday") else rng.choice([8, 9, 10, 11, 15, 16, 17, 18])
    end = datetime(2026, 12, day, rng.choice([12, 16, 20]))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        p = Platform(seed, end, tmp)
        faults.noise(p)
        if fault in faults.SET_B + faults.SET_C:
            faults.busy(p)
        signal, truth = fault(p)
        p.save(out, signal, drop=truth.pop("drop", ()))
    return {"fault": fault.__name__, **truth}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=27)
    ap.add_argument("--out", default="incidents")
    ap.add_argument("--truth", default="eval/truth.json")
    ap.add_argument("--set", choices=["a", "b", "c", "injection"], default="a")
    a = ap.parse_args()
    # shuffled, so the folder number says nothing about the fault
    todo = [(f, "dev") for f in faults.DEV] + [(f, "held_out") for f in faults.HELD_OUT]
    if a.set == "b":
        todo = [(f, "set_b") for f in faults.SET_B]
    if a.set == "c":
        todo = [(f, "set_c") for f in faults.SET_C]
    if a.set == "injection":
        todo = [(faults.poisoned_files, "injection")]
    random.Random(a.seed).shuffle(todo)
    truth = {}
    for i, (fault, split) in enumerate(todo, 1):
        name = f"{dict(a='inc', b='new', c='final', injection='poison')[a.set]}-{i:02d}"
        truth[name] = {**build(fault, a.seed * 100 + i, Path(a.out) / name), "split": split}
        print("made", name)
    Path(a.truth).write_text(json.dumps(truth, indent=1), newline="\n")


if __name__ == "__main__":
    main()
