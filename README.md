# 🎾 How Much Is a Seed Worth?

How tournament seeding shapes success in Grand Slam tennis.

We study men's (ATP) and women's (WTA) singles at all four Grand Slams. The analysis
compares 32 seeds, 16 seeds, and no seed protection, keeping the players and their
estimated strengths the same across draw formats.

## Get started

Install the dependencies from the repository folder. The project was tested with
Python 3.13.

```bash
python -m pip install -r requirements.txt
```

Open the Streamlit app:

```bash
python -m streamlit run app.py
```

Follow the Local URL shown in the terminal. The app uses the saved files in
`outputs/`, so you can explore the results without downloading the raw data or
rerunning the analysis.

## Run the analysis

Download the [tennis data archive](https://github.com/Aneeshers/tennis-sackmann-archive)
and place it beside this repository:

```text
project/
├── tennis-seed-protection/
└── tennis-sackmann-archive-main/
    ├── atp/
    └── wta/
```

Keep the annual main-tour match files for both tours, including earlier years
used to build Elo ratings. Then run:

```bash
python run_analysis.py ../tennis-sackmann-archive-main
```

A full run takes about 5–6 minutes in our tested environment. It replaces
`outputs/results.json` and the six CSV exports. The raw data stays unchanged.
Adjust the archive path if needed.

## Report figures

```bash
python -m src.plots
```

This reads the saved results and replaces the PNG charts and tables in `figures/`.
The app and report exports share the same plotting code. The report is maintained
separately from the code, so edits to its text or layout do not require changes
to this repository.

## Project layout

| File or folder | Purpose |
| --- | --- |
| `run_analysis.py` | Run the full analysis and save results |
| `app.py` | Explore results and tournament brackets in Streamlit |
| `src/` | Data preparation, models, simulations, and plots |
| `outputs/` | Saved results and data used by the app and figures |
| `figures/` | PNG charts, tables, and bracket examples for the report |
| `tests/` | Checks for bracket paths and match probabilities |

## Study notes

- Historical results cover 2002–2025. Models are trained on 2002–2018 matches;
  testing and simulations cover 2019–2025.
- Historical charts use actual seeds. Simulations assign seeds by ranking within
  each tournament, following the [Grand Slam draw rules](https://www.world.tennis/media/5986/grand-slam-rulebook-2026-f2.pdf#page=35).
  This offers a consistent comparison, while individual events may have used
  different seeding decisions.
- Historical advancement includes walkovers, retirements, and defaults. The main
  models and Elo updates exclude those outcomes. Missing rankings use rank 1,500;
  player IDs and unresolved seed labels remain as recorded.
- The main simulation averages 10,000 draws per event and format; the rankings-only
  check uses 2,000. The 95% intervals describe variation across tournaments, with
  estimated player strengths held fixed.
- Each bracket example simulates a full 128-player tournament and displays its
  final 16. It shows one possible outcome; the summary charts average many draws.

Data: [Jeff Sackmann archive](https://github.com/Aneeshers/tennis-sackmann-archive) ·
[CC BY-NC-SA 4.0 license](https://creativecommons.org/licenses/by-nc-sa/4.0/).
