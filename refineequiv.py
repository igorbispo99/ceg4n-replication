#!/usr/bin/env python3
"""RefineEquiv: practical equivalence workflows built on CEG4N.

This source-checkout CLI delegates numerical work to the existing CEG4N harness.
The CEG4N method and implementation are credited in CITATION.cff and docs/PROVENANCE.md.
"""

import argparse
import datetime
import json
import math
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
VERSION = "0.2.0-dev"
BENCHMARKS = ("iris_4x2", "iris_10x2", "iris_15x2")


def positive_int(value):
    value = int(value)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return value


def positive_float(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("must be finite and greater than zero")
    return value


def run_label(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value):
        raise argparse.ArgumentTypeError("use 1–128 letters, digits, dots, underscores or hyphens, starting with a letter or digit")
    return value


def check_environment(verifier, root=ROOT):
    """Check local dependencies; do not download anything or execute a verifier."""
    python = root / ".venv/bin/python"
    artifact = root / "vendor/ceg4n-experiments"
    checks = [("Python environment", python.is_file(), "bash scripts/bootstrap.sh"),
              ("CEG4N artifact", (artifact / "ceg4n/src/ceg4n/ceg4n.py").is_file(), "bash scripts/bootstrap.sh")]
    if verifier == "ESBMC":
        checks.extend((name, os.access(root / ".tools/bin" / name, os.X_OK), remedy) for name, remedy in
                      (("esbmc", "bash scripts/install_tools.sh"), ("onnx2c", "bash scripts/build_onnx2c.sh")))
    if all(ok for _, ok, _ in checks[:2]):
        env = os.environ.copy()
        env.update(PYTHONPATH=os.pathsep.join(str(artifact / p) for p in
                   ("ceg4n/src", "libs/nnenum/src", "libs/nnequiv/src")), CUDA_VISIBLE_DEVICES="")
        try:
            probe = subprocess.run([str(python), "-c", "import psutil; import ceg4n.ceg4n"],
                                   cwd=artifact / "ceg4n", env=env, capture_output=True, text=True, timeout=30)
            checks.append(("Runtime imports", probe.returncode == 0, "bash scripts/bootstrap.sh"))
            if probe.returncode:
                print(probe.stderr.strip(), file=sys.stderr)
        except (OSError, subprocess.TimeoutExpired) as exc:
            checks.append(("Runtime imports", False, "bash scripts/bootstrap.sh"))
            print(str(exc), file=sys.stderr)
    for name, ok, remedy in checks:
        print(f"{'OK' if ok else 'MISSING'}  {name}" + ("" if ok else f" — run: {remedy}"), flush=True)
    return all(ok for _, ok, _ in checks)


def run_workflow(args, parser):
    esbmc_options = args.multi_property or args.pairwise or args.witnesses or args.search_near or args.esbmc_encoding
    if args.verifier != "ESBMC" and esbmc_options:
        parser.error("encoding, multi-property, pairwise and witness options require --verifier ESBMC")
    if args.search_near and not args.witnesses:
        parser.error("--search-near requires --witnesses")
    if args.exclusion_radius is not None and not args.witnesses:
        parser.error("--exclusion-radius requires --witnesses")
    label = args.label or ("refineequiv-" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    if (ROOT / "runs" / label).exists():
        parser.error(f"runs/{label} already exists; choose a new --label to preserve the existing run")
    cmd = [str(ROOT / ".venv/bin/python"), str(ROOT / "scripts/run_smoke.py"), "--entry", "api",
           "--benchmark", args.benchmark, "--verifier", args.verifier, "--size", str(args.size),
           "--objective", "weighted", "--search", args.search, "--seed", str(args.seed),
           "--timeout", str(args.timeout), "--label", label, "--live"]
    if args.verifier == "ESBMC":
        cmd.extend(["--esbmc-encoding", args.esbmc_encoding or "fixedbv", "--esbmc-solver", "boolector"])
    if args.property_id:
        cmd.extend(["--property-id", args.property_id])
    for enabled, flag in ((args.multi_property, "--multi-property"), (args.pairwise, "--pairwise"),
                          (args.search_near, "--search-near")):
        if enabled:
            cmd.append(flag)
    if args.witnesses:
        cmd.extend(["--witnesses", str(args.witnesses), "--exclusion-radius", str(args.exclusion_radius or 2.0**-10)])
    print("RefineEquiv — built on CEG4N (Matos Jr., Bessa, Manino, Song and Cordeiro)", flush=True)
    print(shlex.join(cmd), flush=True)
    if args.dry_run:
        return 0
    if not check_environment(args.verifier):
        return 1
    properties = json.loads((ROOT / "vendor/ceg4n-experiments/data/properties" / f"{args.benchmark}.json").read_text())
    selected = [p for p in properties if p["ball_size"] == args.size
                and (args.property_id is None or p["id"] == args.property_id)]
    if not selected:
        parser.error("no artifact properties match --benchmark, --size and --property-id")
    print("Exit codes describe process execution. Read upstream statistics and histories for the loop outcome.", flush=True)
    return subprocess.run(cmd, cwd=ROOT).returncode


def inspect_run(directory):
    """Read the saved record without interpreting completion as an equivalence proof."""
    directory = directory.resolve()
    result = json.loads((directory / "result.json").read_text())
    statistics = []
    for path in sorted(directory.glob("upstream-output/stats-*/*.json")):
        stats = json.loads(path.read_text())
        statistics.append({"path": str(path.relative_to(directory)), "benchmark": stats["benchmark"],
                           "failure": stats["failure"], "bits_sequences": stats["bits_sequences"],
                           "iteration": stats["iteration"]})
    print(json.dumps({"execution": result, "statistics": statistics,
                      "interpretation": "Process completion is not an equivalence proof. Review terminal.log, "
                      "upstream-output/history-* (including discarded witnesses), numerical semantics and docs/USAGE.md."},
                     indent=2, ensure_ascii=False))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="RefineEquiv: neural network equivalence workflows built on CEG4N.",
                                     epilog="Validated scope: Iris original-versus-quantized top-1 checks. See docs/USAGE.md.")
    parser.add_argument("--version", action="version", version=f"RefineEquiv {VERSION}")
    commands = parser.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="check local runtime and backend dependencies")
    doctor.add_argument("--verifier", choices=("ESBMC", "NNEQUIV"), default="ESBMC")
    run = commands.add_parser("run", help="quantize and check a supported Iris network using the CEG4N loop")
    run.add_argument("--benchmark", choices=BENCHMARKS, default="iris_4x2")
    run.add_argument("--verifier", choices=("ESBMC", "NNEQUIV"), default="ESBMC")
    run.add_argument("--size", type=float, choices=(0.01, 0.03, 0.05), default=0.01, help="artifact input-box radius")
    run.add_argument("--property-id", help="select one property ID at the given radius, e.g. 1.01")
    run.add_argument("--search", choices=("nsgaii", "greedy"), default="nsgaii", help="CEG4N search or our greedy extension")
    run.add_argument("--seed", type=int, default=7777)
    run.add_argument("--timeout", type=positive_int, default=1800, help="whole-run time limit in seconds (default: 1800)")
    run.add_argument("--label", type=run_label, help="new directory name under runs/ (default: UTC timestamp)")
    run.add_argument("--esbmc-encoding", choices=("fixedbv", "floatbv"), help="ESBMC: fixed point (default) or IEEE float encoding")
    run.add_argument("--multi-property", action="store_true", help="ESBMC: retain witnesses for multiple claims")
    run.add_argument("--pairwise", action="store_true", help="ESBMC: separate assertions for class pairs")
    run.add_argument("--witnesses", type=positive_int, default=0, help="ESBMC: enable our extension with up to N calls per property")
    run.add_argument("--exclusion-radius", type=positive_float, help="witness exclusion radius (default: 2^-10; requires --witnesses)")
    run.add_argument("--search-near", action="store_true", help="search excluded neighborhoods in float32 (requires --witnesses)")
    run.add_argument("--dry-run", action="store_true", help="print the command without dependency checks or execution")
    inspect = commands.add_parser("inspect", help="read a run record as JSON; does not certify equivalence")
    inspect.add_argument("directory", type=Path, help="path to a run directory containing result.json")
    commands.add_parser("cite", help="print this tool's citation and its CEG4N references")
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            return 0 if check_environment(args.verifier) else 1
        if args.command == "run":
            return run_workflow(args, parser)
        if args.command == "inspect":
            return inspect_run(args.directory)
        print((ROOT / "CITATION.cff").read_text(), end="")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"RefineEquiv: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
