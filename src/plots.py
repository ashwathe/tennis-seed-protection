"""Shared figures for Streamlit and report exports; never refits the analysis.

Run ``python -m src.plots`` from the repository to export PNG figures and tables.
"""

import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "tennis-matplotlib"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .constants import GROUPS, HIST_GROUPS

ROOT = Path(__file__).resolve().parents[1]
FULL_MODEL = "Rank + Elo + surface Elo"
MODELS = ["Rank only", "Rank + Elo", FULL_MODEL]
FORMATS = {"32": "32 seeds", "16": "16 seeds", "none": "No seed protection"}
STAGES = {
    "reach_r64": "Second round", "reach_r32": "Third round",
    "reach_r16": "Fourth round", "reach_qf": "Quarterfinal",
    "reach_sf": "Semifinal", "reach_f": "Final", "win_title": "Champion",
}
COLORS = {"atp": "#226344", "wta": "#B66A38"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.labelcolor": "#344054", "text.color": "#172B45",
    "axes.titleweight": "bold", "figure.facecolor": "white",
    "savefig.facecolor": "white",
})


def load_outputs(directory=ROOT / "outputs"):
    directory = Path(directory)
    tables = {name: pd.read_csv(directory / f"{name}.csv",
                               dtype={"draw_format": str})
              for name in ("model_metrics", "match_predictions",
                           "historical_advancement", "simulation_probabilities")}
    tables["results"] = json.loads((directory / "results.json").read_text())
    return tables


def select_scope(frame, tours, years, tournaments):
    return frame.loc[frame.tour.isin(tours) & frame.year.between(*years)
                     & frame.tournament.isin(tournaments)].copy()


def historical_rates(frame):
    rows = []
    for (tour, group), part in frame.groupby(["tour", "seed_group"]):
        for label, threshold in (("Third round", 2), ("Fourth round", 3),
                                 ("Quarterfinal", 4), ("Champion", 7)):
            rows.append(dict(tour=tour, seed_group=group, stage=label, n=len(part),
                             percent=100 * part.stage_index.ge(threshold).mean()))
    return pd.DataFrame(rows)


def draw_effects(frame, model=FULL_MODEL, metric="win_title", draw="32", baseline="none"):
    """Pair players within events, then bootstrap events as in simulation.py.

    Equal weight per event; intervals describe variation across selected events.
    One event has no event-bootstrap interval, represented by NaN.
    """
    data = frame.loc[frame.model.eq(model)]
    keys = ["tour", "year", "tournament", "tournament_id", "player_id", "ranking_group"]
    paired = data.loc[data.draw_format.eq(draw), keys + [metric]].merge(
        data.loc[data.draw_format.eq(baseline), keys + [metric]],
        on=keys, suffixes=("_draw", "_baseline"), validate="one_to_one")
    paired["difference"] = 100 * (paired[f"{metric}_draw"] - paired[f"{metric}_baseline"])
    per_event = paired.groupby(["tour", "year", "tournament", "ranking_group"]).difference.mean()
    rows = []
    for (tour, group), values in per_event.groupby(level=["tour", "ranking_group"]):
        values = values.to_numpy()
        low = high = np.nan
        if len(values) > 1:
            boot = np.random.default_rng(3).integers(0, len(values), (5000, len(values)))
            low, high = np.percentile(values[boot].mean(axis=1), [2.5, 97.5])
        rows.append(dict(tour=tour, ranking_group=group, mean_pp=values.mean(),
                         lower_pp=low, upper_pp=high, n_events=len(values)))
    return pd.DataFrame(rows)


def model_scores(predictions):
    rows = []
    for (tour, model), part in predictions.groupby(["tour", "model"]):
        p = np.clip(part.player_a_win_probability.to_numpy(), 1e-15, 1 - 1e-15)
        y = part.player_a_won.to_numpy()
        rows.append(dict(tour=tour, model=model, n_test=len(part),
                         accuracy_percent=100 * np.mean((p >= .5) == y),
                         log_loss=-np.mean(y * np.log(p) + (1-y) * np.log1p(-p)),
                         brier_score=np.mean((p-y)**2)))
    return pd.DataFrame(rows)


def calibration_bins(predictions, model=FULL_MODEL):
    data = predictions.loc[predictions.model.eq(model)].copy()
    p = data.player_a_win_probability
    data["predicted"] = np.maximum(p, 1-p)
    data["observed"] = np.where(p >= .5, data.player_a_won, 1-data.player_a_won)
    data["bin"] = np.minimum(((data.predicted-.5)*10).astype(int), 4)
    return data.groupby(["tour", "bin"]).agg(
        predicted=("predicted", "mean"), observed=("observed", "mean"),
        n=("observed", "size")).reset_index()


def plot_draw_effects(effects, title):
    fig, ax = plt.subplots(figsize=(10.5, 4.9), layout="constrained")
    tours = sorted(effects.tour.unique())
    x = np.arange(len(GROUPS))
    width = .72 / len(tours)
    for i, tour in enumerate(tours):
        data = effects.loc[effects.tour.eq(tour)].set_index("ranking_group").reindex(GROUPS)
        pos = x + (i-(len(tours)-1)/2)*width
        ax.bar(pos, data.mean_pp, width=width, color=COLORS[tour], label=tour.upper())
        valid = data.lower_pp.notna()
        if valid.any():
            ax.errorbar(pos[valid], data.mean_pp[valid],
                        yerr=np.maximum(0, np.array([data.mean_pp[valid]-data.lower_pp[valid],
                                                    data.upper_pp[valid]-data.mean_pp[valid]])),
                        fmt="none", ecolor="#172B45", capsize=3, linewidth=1)
    ax.axhline(0, color="#667085", linewidth=.9)
    ax.set(xticks=x, xticklabels=GROUPS, xlabel="Rank among players in the tournament",
           ylabel="Change in chance (percentage points)", title=title)
    ax.grid(axis="y", alpha=.15)
    ax.set_axisbelow(True)
    ax.legend(frameon=False)
    return fig


def plot_historical_advancement(rates, stages=None):
    tours = sorted(rates.tour.unique())
    stages = stages or ["Third round", "Fourth round", "Quarterfinal", "Champion"]
    fig, axes = plt.subplots(len(tours), len(stages), figsize=(max(6.5, 3*len(stages)), 2.9*len(tours)),
                             squeeze=False, layout="constrained")
    for row, tour in enumerate(tours):
        for col, stage in enumerate(stages):
            ax = axes[row, col]
            part = rates.loc[rates.tour.eq(tour) & rates.stage.eq(stage)].set_index("seed_group").reindex(HIST_GROUPS)
            ax.barh(np.arange(7), part.percent, color=COLORS[tour])
            ax.set(yticks=np.arange(7), yticklabels=HIST_GROUPS if col == 0 else [""]*7,
                   xlim=(0, 105), xticks=[0, 25, 50, 75, 100], xlabel="Players reaching stage (%)",
                   title=f"{tour.upper()} · {stage}")
            ax.invert_yaxis()
            ax.grid(axis="x", alpha=.15)
            ax.set_axisbelow(True)
            for y, v in enumerate(part.percent):
                if pd.notna(v):
                    label = "<0.1" if 0 < v < .05 else f"{v:.1f}"
                    ax.text(v+1.3, y, label, va="center", fontsize=8)
    return fig


def plot_player_probabilities(data):
    fig, ax = plt.subplots(figsize=(10.5, 4.7), layout="constrained")
    for fmt, color, marker in (("32", "#226344", "o"), ("16", "#8B963E", "s"), ("none", "#B66A38", "^")):
        part = data.loc[data.draw_format.eq(fmt)]
        if not part.empty:
            ax.plot(range(7), 100*part.iloc[0][list(STAGES)].astype(float),
                    marker=marker, color=color, label=FORMATS[fmt])
    ax.set(xticks=range(7), xticklabels=["R64", "R32", "R16", "QF", "SF", "Final", "Champion"],
           ylim=(0, 103), ylabel="Chance (%)", title=f"{data.iloc[0].player_name} · chances of advancing and winning")
    ax.grid(axis="y", alpha=.15)
    ax.legend(frameon=False)
    return fig


def figure_bytes(fig):
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=220, bbox_inches="tight")
    return buffer.getvalue()


def probability_table(frame, model=FULL_MODEL, metric="win_title"):
    data = frame.loc[frame.model.eq(model)]
    event = data.groupby(["tour", "year", "tournament", "ranking_group", "draw_format"])[metric].mean()
    table = (100*event.groupby(["tour", "ranking_group", "draw_format"]).mean()).unstack("draw_format")
    return table.reindex(columns=list(FORMATS)).rename(columns=FORMATS).reset_index().sort_values(
        ["tour", "ranking_group"], key=lambda x: x.map({g:i for i,g in enumerate(GROUPS)}) if x.name=="ranking_group" else x)


def history_check_table(results, tours=("atp", "wta"), model=FULL_MODEL):
    rows = []
    for tour in tours:
        r = results[tour]
        sim = r["sim" if model==FULL_MODEL else "sim_rankonly"]["17-32"]["R32"]
        rows.append({"Tour": tour.upper(), "Actual 1990–2000 (%)": r["era"]["1990-2000"]["R32"],
                     "Actual 2002–2025 (%)": r["era"]["2002-2025"]["R32"],
                     "Simulated 16 seeds (%)": sim["16"], "Simulated 32 seeds (%)": sim["32"]})
    return pd.DataFrame(rows)


def plot_table(frame, title, formats=None):
    """Compact report table using the same values displayed in the app."""
    from textwrap import fill
    formatted = frame.copy()
    for column in formatted:
        if pd.api.types.is_numeric_dtype(formatted[column]):
            fmt = (formats or {}).get(column, ".1f")
            formatted[column] = formatted[column].map(lambda v: format(v, fmt) if pd.notna(v) else "—")
    fig, ax = plt.subplots(figsize=(10.5, max(2, .33*(len(frame)+2))), layout="constrained")
    ax.axis("off")
    ax.set_title(title, pad=12)
    table = ax.table(cellText=formatted.to_numpy(), colLabels=[fill(str(c), 21) for c in frame.columns],
                     cellLoc="center", loc="center", bbox=[0, 0, 1, .94])
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor("#DCE5DA")
        cell.set_linewidth(.5)
        cell.set_facecolor("#EAF0E4" if row==0 else "white")
        if row==0:
            cell.set_text_props(weight="bold", color="#214F35")
    return fig


def plot_bracket(bracket, title, highlight=None, simulated=False):
    """Final 16 from a complete bracket; each column follows actual/sample winners."""
    rounds = ["R16", "QF", "SF", "F"]
    fig, ax = plt.subplots(figsize=(14, 9), layout="constrained")
    ax.set(xlim=(-.05, 4.95), ylim=(-.8, 16.2), title=title)
    ax.axis("off")
    for i, label in enumerate(["Round of 16", "Quarterfinals", "Semifinals", "Final", "Champion"]):
        ax.text(i+.02, 15.8, label, fontsize=10, color="#226344", weight="bold")
    positions = {}
    labels = {}
    for i, match in enumerate(bracket["R16"]):
        for side, offset in (("a",0),("b",1)):
            pid = match[f"{side}_id"]
            positions[pid] = 15-(2*i+offset)
            seed = match[f"{side}_seed"]
            labels[pid] = f"{match[f'{side}_name']}" + (f" [{seed}]" if seed is not None else "")
    def label(pid, x, y):
        from textwrap import shorten
        text = shorten(labels[pid], width=29, placeholder="…")
        ax.text(x+.02, y+.09, text, fontsize=8, color="#226344" if pid==highlight else "#25352A",
                weight="bold" if pid==highlight else "normal", va="bottom")
    for pid,y in positions.items():
        label(pid,0,y)
    for col, r in enumerate(rounds):
        next_positions = {}
        for match in bracket[r]:
            a,b,w = match["a_id"],match["b_id"],match["winner_id"]
            ya,yb = positions[a], positions[b]
            y = (ya+yb)/2
            for pid, py in ((a,ya),(b,yb)):
                ax.plot([col, col+.86], [py,py], color="#226344" if pid==highlight else "#9AAA9D", lw=1)
            ax.plot([col+.86,col+.86],[ya,yb],color="#9AAA9D",lw=1)
            ax.plot([col+.86,col+1],[y,y],color="#9AAA9D",lw=1)
            label(w,col+1,y)
            if simulated:
                chance = match["a_win_probability"] if w==a else 1-match["a_win_probability"]
                detail = f"Winner's pre-match chance: {100*chance:.0f}%"
            else:
                detail = match["score"]
            ax.text(col+1+.02,y-.07,detail,fontsize=6.6,color="#657366",va="top")
            next_positions[w] = y
        positions = next_positions
    return fig


def export_figures(output_dir=ROOT / "figures"):
    tables = load_outputs()
    dest = Path(output_dir)
    dest.mkdir(parents=True, exist_ok=True)
    figures = {
        "historical_advancement": plot_historical_advancement(historical_rates(tables["historical_advancement"])),
        "title_draw_benefit": plot_draw_effects(draw_effects(tables["simulation_probabilities"]), "Champion probability · 32 seeds minus no protection"),
        "third_round_draw_benefit": plot_draw_effects(draw_effects(tables["simulation_probabilities"], metric="reach_r32", baseline="16"), "Third-round probability · 32 seeds minus 16 seeds"),
    }
    for metric, stem in (("win_title", "title_probabilities"), ("reach_r32", "third_round_probabilities")):
        frame = probability_table(tables["simulation_probabilities"], metric=metric)
        frame["tour"] = frame.tour.str.upper()
        frame = frame.rename(columns={"tour":"Tour", "ranking_group":"Rank in field"})
        figures[stem] = plot_table(frame, f"{STAGES[metric]} probability per player (%)",
                                   {label:".2f" for label in FORMATS.values()})
    metrics = tables["model_metrics"].rename(columns={"tour":"Tour", "model":"Model", "log_loss":"Log loss", "brier_score":"Brier score", "accuracy_percent":"Accuracy (%)"})
    metrics["Tour"] = metrics.Tour.str.upper()
    figures["model_performance"] = plot_table(metrics[["Tour","Model","Log loss","Brier score","Accuracy (%)"]], "Held-out match predictions", {"Log loss":".4f","Brier score":".4f"})
    calibration = calibration_bins(tables["match_predictions"])
    calibration["Tour"] = calibration.tour.str.upper()
    calibration["Range"] = calibration["bin"].map(lambda k:f"{50+10*k}–{60+10*k}%")
    calibration["Predicted (%)"] = calibration.predicted*100
    calibration["Observed (%)"] = calibration.observed*100
    figures["predicted_vs_observed"] = plot_table(calibration[["Tour","Range","Predicted (%)","Observed (%)","n"]], "Full model · predicted versus observed favorite wins", {"n":",.0f"})
    figures["historical_check"] = plot_table(history_check_table(tables["results"]), "Entrants ranked 17–32 · reaching the third round")
    actual_path = ROOT / "outputs" / "actual_bracket_matches.csv"
    strength_path = ROOT / "outputs" / "bracket_strengths.csv"
    if actual_path.exists() and strength_path.exists():
        from .brackets import actual_bracket, simulate_bracket
        actual = pd.read_csv(actual_path)
        strengths = pd.read_csv(strength_path)
        sample = strengths.loc[strengths.tour.eq("atp") & strengths.year.eq(2025) & strengths.tournament.eq("US Open") & strengths.model.eq(FULL_MODEL)]
        event_id = sample.iloc[0].tournament_id
        recorded = actual.loc[actual.tour.eq("atp") & actual.tournament_id.eq(event_id)]
        figures["actual_bracket_example"] = plot_bracket(actual_bracket(recorded), "2025 US Open · ATP actual results")
        figures["simulated_bracket_example"] = plot_bracket(simulate_bracket(sample, "32", 1), "2025 US Open · ATP simulated example 1 · 32 seeds", simulated=True)
    for name, fig in figures.items():
        period = "2002–2025" if name == "historical_advancement" else "2019–2025"
        model = f" · {FULL_MODEL}" if name in ("title_draw_benefit", "third_round_draw_benefit", "title_probabilities", "third_round_probabilities") else ""
        fig.suptitle(f"ATP and WTA · All four Grand Slams · {period}{model}", fontsize=9, color="#667085")
        if name=="historical_check":
            fig.suptitle("Actual: 1990–2000 / 2002–2025 · Simulated: 2019–2025 · All four Grand Slams", fontsize=9, color="#667085")
        if name.endswith("bracket_example"):
            fig.suptitle("Final 16 from a complete 128-player tournament · Actual paths may be rotated from official draw order" if name.startswith("actual") else
                         "Final 16 from one sampled 128-player tournament · Full model · Percentages are pre-match win chances", fontsize=9, color="#667085")
        (dest / f"{name}.png").write_bytes(figure_bytes(fig))
        plt.close(fig)
    print(f"Exported {len(figures)} charts and tables as PNG to {dest.resolve()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "figures")
    export_figures(parser.parse_args().output_dir)
