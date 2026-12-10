"""Run the original analysis using a local tennis archive directory.

Usage: python run_analysis.py ../tennis-sackmann-archive-main
The default output is outputs/results.json inside this repository.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from src.analysis import compare_eras, historical_seed_performance
from src.brackets import bracket_tables
from src.constants import STUDY_END_YEAR
from src.data import grand_slam_matches, load
from src.models import elo, train_and_evaluate_models
from src.simulation import run_simulations


def run_analysis(root, include_incomplete=False, export_tables=None):
    """Apply the agreed study cutoff and match-outcome policies."""
    out = {}
    for tour in ["atp", "wta"]:
        data = load(root, tour)
        data = data[data.year <= STUDY_END_YEAR].copy().reset_index(drop=True)
        elo(data, include_incomplete=include_incomplete)
        games = grand_slam_matches(data)
        history_records = [] if export_tables is not None else None
        predictions = [] if export_tables is not None else None
        probabilities = [] if export_tables is not None else None
        results = historical_seed_performance(games, records=history_records)
        model_results, betas = train_and_evaluate_models(
            games, include_incomplete=include_incomplete, prediction_tables=predictions
        )
        results.update(model_results)
        results.update(
            run_simulations(games, betas, tour, probability_tables=probabilities)
        )
        results["era"] = compare_eras(games)
        results["policies"] = {
            "study_end_year": STUDY_END_YEAR,
            "include_retirements_and_defaults": include_incomplete,
            "missing_rank_fallback": 1500,
            "player_ids_merged": False,
        }
        out[tour] = results
        if export_tables is not None:
            metrics = pd.DataFrame(
                [
                    {
                        "model": model,
                        "n_train": results["n_train"],
                        "n_test": results["n_test"],
                        "accuracy_percent": scores["acc"],
                        "log_loss": scores["logloss"],
                        "brier_score": scores["brier"],
                    }
                    for model, scores in results["models"].items()
                ]
            )
            tables = {
                "model_metrics": metrics,
                "match_predictions": pd.concat(predictions, ignore_index=True),
                "historical_advancement": pd.DataFrame(history_records),
                "simulation_probabilities": pd.concat(probabilities, ignore_index=True),
                **bracket_tables(games, betas),
            }
            for name, table in tables.items():
                table.insert(0, "tour", tour)
                export_tables.setdefault(name, []).append(table)
    return out


def print_results(out):
    """Print a compact model summary; full results are in the saved outputs."""
    for t, o in out.items():
        print(
            f"\n{t.upper()}: {o['n_events']} historical events, "
            f"{o['n_sim_events']} simulated events; "
            f"{o['n_train']:,} training / {o['n_test']:,} test matches"
        )
        for model, scores in o["models"].items():
            print(
                f"  {model}: accuracy {scores['acc']:.1f}%, "
                f"log loss {scores['logloss']:.4f}, Brier {scores['brier']:.4f}"
            )


def save_results(out, output_path):
    """Save results, creating the output directory when needed."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w") as output:
        json.dump(out, output, indent=1)


def save_exports(tables, output_path):
    """Save canonical CSVs beside results.json, isolating comparison-run exports."""
    output_path = Path(output_path)
    directory = output_path.parent
    if output_path.name != "results.json":
        directory = directory / f"{output_path.stem}_tables"
    directory.mkdir(parents=True, exist_ok=True)
    for name, parts in tables.items():
        pd.concat(parts, ignore_index=True).to_csv(
            directory / f"{name}.csv", index=False
        )
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", help="Path to the local tennis archive folder")
    parser.add_argument(
        "--include-incomplete",
        action="store_true",
        help="Include retirements and defaults in fitting and Elo for sensitivity checks",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "outputs" / "results.json",
        help="Output JSON path (default: this repository's outputs/results.json)",
    )
    args = parser.parse_args()
    tables = {}
    out = run_analysis(
        args.data_root,
        include_incomplete=args.include_incomplete,
        export_tables=tables,
    )
    save_results(out, args.output)
    directory = save_exports(tables, args.output)
    print_results(out)
    print(f"Saved results to {args.output.resolve()}")
    print(f"Saved detailed CSVs to {directory.resolve()}")


if __name__ == "__main__":
    main()
