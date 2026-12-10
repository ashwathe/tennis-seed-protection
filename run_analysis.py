"""Run the original analysis using a local tennis archive directory.

Usage: python run_analysis.py ../tennis-sackmann-archive-main
The default output is outputs/results.json inside this repository.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from src.analysis import compare_eras, historical_seed_performance
from src.data import grand_slam_matches, load
from src.models import elo, train_and_evaluate_models
from src.simulation import run_simulations


def run_analysis(root):
    """Run each step in the original order without changing calculations."""
    out = {}
    for tour in ["atp", "wta"]:
        data = load(root, tour)
        elo(data)
        games = grand_slam_matches(data)
        results = historical_seed_performance(games)
        model_results, betas = train_and_evaluate_models(games)
        results.update(model_results)
        results.update(run_simulations(games, betas, tour))
        results["era"] = compare_eras(games)
        out[tour] = results
    return out


def print_results(out):
    """Keep the existing console summaries."""
    for t, o in out.items():
        print(
            "=====",
            t,
            {k: v for k, v in o.items() if not k.startswith("sim") and k != "hist"},
        )
        print(pd.DataFrame(o["hist"]).T)
        for key in ("sim", "sim_rankonly"):
            print(key)
            for g_, q in o[key].items():
                print(g_, "W", q["W"], "\n     R32", q["R32"], "\n     R16", q["R16"])


def save_results(out, output_path):
    """Save results, creating the output directory when needed."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w") as output:
        json.dump(out, output, indent=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", help="Path to the local tennis archive folder")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "outputs" / "results.json",
        help="Output JSON path (default: this repository's outputs/results.json)",
    )
    args = parser.parse_args()
    out = run_analysis(args.data_root)
    save_results(out, args.output)
    print_results(out)
    print(f"Saved results to {args.output.resolve()}")


if __name__ == "__main__":
    main()
