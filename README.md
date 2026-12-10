# Seed protection in Grand Slam tennis

## Setup

Keep the data archive beside the code repository:

```text
project/
├── tennis-seed-protection/
└── tennis-sackmann-archive-main/
    ├── atp/
    └── wta/
```

Download and extract the [data archive](https://github.com/Aneeshers/tennis-sackmann-archive),
or clone it alongside the repository. Keep the annual main-tour singles CSV files
for both tours: Elo ratings use historical matches.

Use a Python environment with the analysis and dashboard dependencies installed.
The pinned versions below were verified with Python 3.13:

```bash
python -m pip install -r requirements.txt
```

## Run

From the code repository:

```bash
python run_analysis.py ../tennis-sackmann-archive-main
```

Adjust the data path if your archive has a different name or location. A full run
took about 5–6 minutes in the verified local environment.

The script creates `outputs/` if necessary and saves to `outputs/results.json`
inside the code repository, replacing the previous file. This default location
stays the same even when the script is launched from another directory.

For a separate comparison run:

```bash
python run_analysis.py ../tennis-sackmann-archive-main --output outputs/comparison.json
```

An explicit relative `--output` path is relative to your current working directory.
Use `run_analysis.py` as the entry point for the complete analysis.

## Code layout

- `run_analysis.py`: command-line entry point and workflow coordinator.
- `src/data.py`: local CSV loading and Grand Slam selection.
- `src/models.py`: Elo ratings and match probability models.
- `src/simulation.py`: draw generation and tournament probability calculations.
- `src/analysis.py`: historical summaries and era comparisons.
- `src/constants.py`: shared group and round labels.
- `src/plots.py`: shared chart functions, compact tables, and PNG exports.
- `src/brackets.py`: recorded bracket paths, explorer inputs, and sampled tournament outcomes.
- `app.py`: Streamlit dashboard reading the saved exports.
- `outputs/results.json`: saved numerical results.
- `outputs/*.csv`: detailed tables shared by the figures and dashboard (see below).
- `figures/`: generated report figures in PNG and PDF formats.
- `report.pdf`: existing report; this command does not regenerate its figures or PDF.

## Data and modeling policies

- Raw CSVs stay unchanged. Loading normalizes surface labels and moves recognized
  entry codes out of seed fields when the entry field is empty or compatible.
  Remaining issues are reported, without automatically deleting duplicate candidates.
- The main study ends in 2025. Later records are excluded before calculating Elo,
  fitting models, summarizing history, or simulating tournaments.
- Historical advancement retains walkovers, retirements, and defaults. Walkovers
  and self-matches never update Elo or enter model fitting. The primary model also
  excludes retirements and defaults from both fitting and Elo updates.
- Unknown surfaces can update overall Elo, but not surface-specific Elo.
- Rankings remain missing in the loaded data. Models and simulated entrant ordering
  retain the rank-1,500 fallback as an assumption; no future or stale ranking is
  substituted. This fallback has not yet received a sensitivity analysis.
- Player IDs are not merged. Potential fragmented identities remain a limitation.
- Historical summaries distinguish replacement seed labels above 32 from unseeded
  players, preserving their original numbers. Conflicting seed labels remain flagged;
  no manual seed corrections are applied. Simulation groups still represent world
  ranking positions among entrants.
- Ratings are measured before each tournament and held fixed within it.

To compare inclusion of retirements and defaults, save a separate result:

```bash
python run_analysis.py ../tennis-sackmann-archive-main --include-incomplete --output outputs/include_incomplete.json
```

This changes only the retirement/default policy relative to the primary run; it
does not reproduce the original analysis's 2026-inclusive scope. Both runs keep
historical advancement records. The output records the selected policies.

`outputs/results.json` is the canonical output from the verified full run with
these policies and the rulebook draw placements below. Earlier comparison files
are not needed for the normal pipeline. `report.pdf` still contains older results
and must be revised before presenting it as a description of the updated pipeline.

## Draw formats

The 32-seed and 16-seed scenarios now use the exact draw lines in the 128-player
columns of the [2026 Official Grand Slam Rule Book, printed pp. 30–31](https://www.world.tennis/media/5986/grand-slam-rulebook-2026-f2.pdf#page=35).
Seeds 1 and 2 occupy lines 1 and 128. The remaining seeds are independently
randomized within groups 3–4, 5–8, 9–12, 13–16, 17–24, and 25–32, using the
positions transcribed in `src/constants.py`. The 16-seed scenario stops after
13–16. Remaining entrants fill vacant lines uniformly at random. The unseeded
scenario randomizes all entrants.

We apply this documented format to historical entrant fields ranked by world
ranking. We do not recreate each event's historical seed-selection rules,
withdrawals, or replacement placements. In particular, these draws do not reproduce
Wimbledon's former men's surface-based seeding.

Each format uses the same entrants and fixed player strengths. The primary model
uses 10,000 sampled brackets per event and format; the rank-only model uses 2,000.
Advancement probabilities are calculated exactly within each sampled bracket and
then averaged. A fixed random seed makes runs reproducible in the same environment.
The normal run command above writes these results to `outputs/results.json`.

## Detailed CSV exports

The normal run also writes six tables, combining ATP and WTA with a `tour`
column. They come from the same computations as `results.json`:

| File | One row represents | Key fields |
| --- | --- | --- |
| `model_metrics.csv` | One evaluated model per tour | Model, training/test counts, accuracy (%), log loss, Brier score |
| `match_predictions.csv` | One held-out match per model | Tournament, year, surface, player A/B IDs and names, A's predicted probability and actual outcome |
| `historical_advancement.csv` | One player per tournament since 2002 | Actual seed label/group and furthest stage reached |
| `simulation_probabilities.csv` | One player per tournament, model, and draw format | Entrant ranking/group and probabilities of reaching each round and winning |
| `actual_bracket_matches.csv` | One recorded match in a 2019–2025 event | Round, opponent/winner IDs and names, actual seeds, and score |
| `bracket_strengths.csv` | One entrant per event and simulation model | Entrant rank and unrounded fitted log-strength for individual bracket examples |

All exported probabilities use a **0–1 scale**. The JSON's simulation summaries
use percentages (0–100), and the CSV's `accuracy_percent` uses 0–100. Historical
`stage_index` runs from 0 (`R128`, first-round exit) to 7 (`W`, champion);
advancement includes walkovers and retirements. Missing seeds remain blank.
Replacement labels and unresolved seed inconsistencies follow the documented
historical summary policy, rather than introducing new corrections.

`match_predictions.csv` includes held-out matches only, after the selected
outcome exclusions. Player A/B follows the fixed random orientation used in
model evaluation, so A is not always the winner. `player_a_won` is 0 or 1.
`tournament_date` is the source tournament date, not the individual match date.

Simulation `entrant_rank` is a player's position among that event's 128 entrants
ordered by world ranking, using the existing missing-rank fallback. It is not
the player's world ranking or actual historical seed. `draw_format` is `32`,
`16`, or `none`; `reach_f` means reaching the final, while `win_title` means
winning it. Probabilities average across sampled draws; the tables do not store
individual sampled brackets. Event-bootstrap intervals remain in `results.json`.

For custom JSON names such as `--output outputs/comparison.json`, the CSVs go
into `outputs/comparison_tables/`, keeping the canonical CSVs intact. A file named
`results.json` writes the CSVs directly beside that JSON file. Outputs are saved
after the full run, and the report/PDF is not regenerated.

Data: Jeff Sackmann, CC BY-NC-SA 4.0.

## Streamlit dashboard

From the code repository:

```bash
python -m streamlit run app.py
```

Open the Local URL printed in the terminal (normally http://localhost:8501).
The green-themed app is intended for classmates with limited tennis knowledge.
Its three sections tell one story:

1. **Tournament results:** observed advancement by actual seed group.
2. **How seeding changes the odds:** title/third-round effects and a compact table
   comparing all three formats. Expandable supporting tables retain the draft's
   model evaluation, predicted-versus-observed win rates, and historical rule-change
   comparison; there is no separate methods page.
3. **Explore a tournament:** tour, year, and Grand Slam filters; recorded or simulated
   final-16 bracket; and an optional player probability comparison.

Year and tournament filters apply to the current chart/table. The historical
rule-change comparison explicitly retains its fixed study-wide periods. Empty
selections show an explanation. Wimbledon 2020 is not offered in the explorer.

The dashboard reads saved outputs. It does not require the raw archive once the
explorer inputs have been prepared. A new full analysis run writes all six CSVs.
To add explorer inputs to an existing verified analysis without recomputing the
thousands of draw averages:

```bash
python -m src.brackets ../tennis-sackmann-archive-main
```

This rebuilds pre-tournament ratings and fits, verifies their training/test counts,
model metrics, coefficients at saved precision, and calibration against
`outputs/results.json`, then writes only the two explorer CSVs. It does not replace
canonical JSON or the original four CSVs. If the checks fail, run the complete
analysis so all outputs use the same inputs and policies.

Recorded brackets follow player-ID connections between rounds, without relying
on match-number ordering. They preserve recorded scores, walkovers, retirements,
and defaults. Match paths are faithful, but top-to-bottom branch order can differ
from the official draw sheet. The view shows the final 16, not the complete draw.

A simulated example samples the **entire 128-player event**, with winners sampled
from the same logistic match probabilities as the main simulation. It then displays
its final 16. Each format uses the rulebook placement code already used by the
analysis. “Generate another example” changes a reproducible random seed, tracked
separately for each event/model/format. These are individual possible outcomes;
they are not brackets stored by the original averaged simulation. Match percentages
are pre-match winner probabilities, not invented set scores.

Historical charts use **actual seeds**; simulations use ranking positions among
entrants. Probability tables give equal weight to each event. Effect intervals
resample events 5,000 times, matching the analysis; they omit uncertainty in model
strengths, and a single selected event has no interval. Rank-only simulation is
available as a sensitivity check. Model checks evaluate held-out matches and do
not refit models when filters change.

## Report figures and tables

```bash
python -m src.plots
```

This updates PNG files (220 dpi) in `figures/`, using the same chart/table functions
as the app. There are no PDF figure exports. Each app chart has a direct Download
PNG button. Shared source links appear in the sidebar; relevant interpretation
notes stay beside their charts. `--output-dir PATH` changes the figure destination.
Old PDF figures and superseded model/calibration charts have been removed;
`report.pdf` itself remains unchanged.

| PNG stem | Content |
| --- | --- |
| `historical_advancement` | Compact actual seed-group advancement panels, 2002–2025 |
| `title_draw_benefit` | Full-model title probability: 32 seeds minus no protection |
| `third_round_draw_benefit` | Full-model third-round probability: 32 seeds minus 16 seeds |
| `title_probabilities` | Table of title probabilities under all formats |
| `third_round_probabilities` | Table of third-round probabilities under all formats |
| `model_performance` | Compact table of held-out model metrics |
| `predicted_vs_observed` | Full-model favorite win rates and match counts |
| `historical_check` | Historical rule-change comparison for entrants ranked 17–32 |
| `actual_bracket_example` | Recorded final 16, ATP 2025 US Open |
| `simulated_bracket_example` | One full-model 32-seed example, same tournament, seed 1 |

The first eight exports cover both tours and all four Slams; simulation and model
checks use 2019–2025. The historical check labels its different periods explicitly.
Bracket examples are exported when both explorer CSVs are available. Report text,
figures, and conclusions still need to be updated in the shared report document.
