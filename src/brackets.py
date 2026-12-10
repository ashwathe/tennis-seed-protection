"""Actual match paths and individual simulated tournaments for the explorer.

Prepare only explorer inputs (without rerunning draw averages):
    python -m src.brackets ../tennis-sackmann-archive-main
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit

from .constants import RO, STUDY_END_YEAR
from .data import grand_slam_matches, load
from .models import elo, train_and_evaluate_models
from .simulation import draws

ROUNDS = list(RO)
EXPLORER_MODELS = ["Rank + Elo + surface Elo", "Rank only"]


def bracket_tables(games, betas):
    """Export recorded matches and the same unrounded strengths used by simulation."""
    g = games[games.year.between(2019, STUDY_END_YEAR)]
    actual = g[["tourney_id", "slam", "year", "round", "winner_id", "winner_name",
                "loser_id", "loser_name", "winner_seed", "loser_seed", "score"]].rename(
                    columns={"tourney_id": "tournament_id", "slam": "tournament"}).copy()
    frames = []
    for (_, _), e in g.groupby(["year", "slam"]):
        players = {}
        for r in e.itertuples():
            players[r.winner_id] = (r.winner_rank, r.we, r.wse)
            players[r.loser_id] = (r.loser_rank, r._asdict()["le"], r.lse)
        ids = np.asarray(list(players))
        a = np.asarray(list(players.values()), dtype=float)
        if len(a) != 128:
            raise ValueError("Explorer requires a complete 128-player field")
        a[:, 0] = np.where(np.isnan(a[:, 0]), 1500, a[:, 0])
        order = np.argsort(a[:, 0], kind="stable")
        names = dict(zip(e.winner_id, e.winner_name))
        names.update(zip(e.loser_id, e.loser_name))
        event = e.iloc[0]
        for model in EXPLORER_MODELS:
            columns, beta = betas[model]
            strength = np.c_[-np.log(a[:, 0]), a[:, 1]/400, a[:, 2]/400][:, columns] @ beta
            frames.append(pd.DataFrame({
                "tournament_id": event.tourney_id, "tournament": event.slam,
                "year": int(event.year), "model": model, "player_id": ids[order],
                "player_name": [names[p] for p in ids[order]],
                "entrant_rank": np.arange(1, 129), "log_strength": strength[order],
            }))
    return {"actual_bracket_matches": actual,
            "bracket_strengths": pd.concat(frames, ignore_index=True)}


def actual_bracket(matches):
    """Reconstruct the knockout tree by winner IDs, not match numbers.

    Winners' branches are placed above losers' branches. This preserves match
    paths, but intentionally makes no claim about official top/bottom draw order.
    """
    by_round = {}
    for r in ROUNDS:
        part = matches[matches["round"].eq(r)]
        if len(part) != 64 // (2**ROUNDS.index(r)):
            raise ValueError(f"Incomplete actual bracket: {r}")
        participants = pd.concat([part.winner_id, part.loser_id])
        if participants.isna().any() or not participants.is_unique:
            raise ValueError(f"Duplicate or missing participants in {r}")
        by_round[r] = {int(row.winner_id): row for row in part.itertuples()}
    result = {r: [] for r in ROUNDS}

    def walk(level, winner):
        row = by_round[ROUNDS[level]].get(int(winner))
        if row is None:
            raise ValueError("Recorded winners do not connect to the next round")
        if level:
            walk(level-1, row.winner_id)
            walk(level-1, row.loser_id)
        def seed(value):
            value = pd.to_numeric(value, errors="coerce")
            return int(value) if pd.notna(value) else None
        result[ROUNDS[level]].append({
            "a_id": int(row.winner_id), "b_id": int(row.loser_id),
            "a_name": row.winner_name, "b_name": row.loser_name,
            "a_seed": seed(row.winner_seed), "b_seed": seed(row.loser_seed),
            "winner_id": int(row.winner_id), "winner_name": row.winner_name,
            "score": str(row.score) if pd.notna(row.score) else "Score unavailable",
        })
    walk(6, next(iter(by_round["F"])))
    for r in ROUNDS:
        if len(result[r]) != len(by_round[r]):
            raise ValueError("Actual bracket contains a disconnected match")
    return result


def simulate_bracket(players, draw_format="32", random_seed=1):
    """Sample all 127 matches; return every round, including a genuine final 16."""
    p = players.sort_values("entrant_rank").reset_index(drop=True)
    if len(p) != 128 or not p.player_id.is_unique or set(p.entrant_rank) != set(range(1,129)):
        raise ValueError("Simulation requires all 128 ranked entrants exactly once")
    rng = np.random.default_rng(random_seed)
    current = draws(np.arange(128), draw_format, 1, rng)[0]
    nseed = 0 if draw_format == "none" else int(draw_format)
    result = {}
    for r in ROUNDS:
        records, winners = [], []
        for a, b in current.reshape(-1, 2):
            left, right = p.iloc[a], p.iloc[b]
            probability = float(expit(left.log_strength-right.log_strength))
            win = a if rng.random() < probability else b
            winner = p.iloc[win]
            winners.append(win)
            records.append({
                "a_id": int(left.player_id), "b_id": int(right.player_id),
                "a_name": left.player_name, "b_name": right.player_name,
                "a_seed": int(left.entrant_rank) if left.entrant_rank <= nseed else None,
                "b_seed": int(right.entrant_rank) if right.entrant_rank <= nseed else None,
                "winner_id": int(winner.player_id), "winner_name": winner.player_name,
                "score": "", "a_win_probability": probability,
            })
        result[r] = records
        current = np.asarray(winners)
    return result


def prepare_explorer(data_root, output_dir):
    """Rebuild ratings/fits, verify against canonical metrics, save two extra CSVs."""
    dest = Path(output_dir)
    canonical = json.loads((dest / "results.json").read_text())
    parts = {}
    for tour in ("atp", "wta"):
        policy = canonical[tour]["policies"]
        if policy["study_end_year"] != STUDY_END_YEAR:
            raise ValueError("Study cutoff differs from saved results")
        incomplete = policy["include_retirements_and_defaults"]
        data = load(data_root, tour)
        data = data[data.year <= STUDY_END_YEAR].copy().reset_index(drop=True)
        elo(data, include_incomplete=incomplete)
        g = grand_slam_matches(data)
        metrics, betas = train_and_evaluate_models(g, include_incomplete=incomplete)
        for key in ("n_train", "n_test", "models", "calib"):
            if metrics[key] != canonical[tour][key]:
                raise ValueError(f"{tour.upper()} {key} differs from saved analysis; run the full pipeline first")
        for name, frame in bracket_tables(g, betas).items():
            frame.insert(0, "tour", tour)
            parts.setdefault(name, []).append(frame)
    for name, frames in parts.items():
        pd.concat(frames, ignore_index=True).to_csv(dest / f"{name}.csv", index=False)
    print(f"Saved actual brackets and verified player strengths to {dest.resolve()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "outputs")
    args = parser.parse_args()
    prepare_explorer(args.data_root, args.output_dir)
