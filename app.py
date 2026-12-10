"""Explore seed protection with: python -m streamlit run app.py."""

import base64

import pandas as pd
import streamlit as st

from src.brackets import actual_bracket, simulate_bracket
from src.constants import SLAMS
from src.plots import (
    FULL_MODEL, FORMATS, ROOT, calibration_bins, draw_effects,
    figure_bytes, historical_rates, history_check_table, load_outputs,
    model_scores, plot_bracket, plot_draw_effects, plot_historical_advancement,
    plot_player_probabilities, plt, probability_table, select_scope,
)

st.set_page_config(page_title="How much is a seed worth?", page_icon="🎾", layout="wide")


def model_name(model):
    return {FULL_MODEL: "Rankings + Elo ratings", "Rank + Elo": "Rankings + overall Elo",
            "Rank only": "Rankings only"}[model]


@st.cache_data(show_spinner="Reading tournament results…")
def read_tables(fingerprint):
    tables = load_outputs()
    for name in ("actual_bracket_matches", "bracket_strengths"):
        path = ROOT / "outputs" / f"{name}.csv"
        tables[name] = pd.read_csv(path) if path.exists() else None
    return tables


def scope_controls(frame, key):
    c1, c2 = st.columns([1, 2])
    lo, hi = int(frame.year.min()), int(frame.year.max())
    years = c1.slider("Years", lo, hi, (lo, hi), key=f"{key}_years")
    slams = c2.multiselect("Grand Slams", SLAMS, default=SLAMS, key=f"{key}_slams")
    data = select_scope(frame, tours, years, slams)
    scope = f"{', '.join(t.upper() for t in tours)} · {years[0]}–{years[1]}\n{', '.join(slams)}"
    if data.empty:
        st.info("No tournaments match your selection. Try another year or choose a Grand Slam.")
        st.stop()
    events = data[["tour", "tournament_id"]].drop_duplicates().groupby("tour").size()
    st.caption(" · ".join(f"{t.upper()}: {n} tournaments" for t,n in events.items()))
    return data, scope


def show_figure(fig, name, scope, note, bracket_view=False):
    fig.suptitle(scope, fontsize=9, color="#657366")
    png = figure_bytes(fig)
    if bracket_view:
        encoded = base64.b64encode(png).decode("ascii")
        st.markdown(f'<div role="region" aria-label="Tournament bracket; scroll horizontally to see later rounds" tabindex="0" style="overflow-x:auto;border:1px solid #DCE5DA;border-radius:8px"><img alt="Tournament final-16 bracket" src="data:image/png;base64,{encoded}" style="display:block;width:1250px;max-width:none"></div>', unsafe_allow_html=True)
        st.caption("Scroll sideways to see the later rounds, or download the full bracket below.")
    else:
        st.pyplot(fig, use_container_width=True)
    st.caption(note)
    st.download_button("Download PNG", png, f"{name}.png", "image/png", key=f"{name}_png")
    plt.close(fig)


def show_table(frame, decimals=1):
    formats = {c:f"{{:,.{decimals}f}}" for c in frame if pd.api.types.is_float_dtype(frame[c])}
    st.dataframe(frame.style.format(formats, na_rep="—"), hide_index=True, use_container_width=True)


st.title("🎾 How Much Is a Seed Worth?")
st.markdown("How tournament seeding shapes success in Grand Slam tennis")
st.caption("A seed is a top player given a place in the draw that keeps them apart from other seeds in the early rounds. "
           "Grand Slam singles tournaments start with 128 players. Players advance through seven rounds to win the title.")
with st.sidebar:
    view = st.radio("Explore", ["Tournament results", "How seeding changes the odds", "Explore a tournament"])
    tours = st.multiselect("Tours", ["atp", "wta"], default=["atp", "wta"], format_func=str.upper)
    st.caption("ATP: men's singles · WTA: women's singles")
    st.divider()
    st.caption("Tournament results: 2002–2025\n\nSimulations: 2019–2025\n\nAll four Grand Slams")
    st.divider()
    st.caption("Data: [Jeff Sackmann archive](https://github.com/Aneeshers/tennis-sackmann-archive) · [License](https://creativecommons.org/licenses/by-nc-sa/4.0/)\n\n"
               "Draw rules: [2026 Grand Slam Rule Book, pp. 30–31](https://www.world.tennis/media/5986/grand-slam-rulebook-2026-f2.pdf#page=35)")
if not tours:
    st.info("Select at least one tour.")
    st.stop()

required = ["results.json", "model_metrics.csv", "match_predictions.csv", "historical_advancement.csv", "simulation_probabilities.csv"]
try:
    paths = [ROOT / "outputs" / n for n in required]
    paths += [p for p in (ROOT/"outputs").glob("*bracket*.csv")]
    fingerprint = tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in paths)
    tables = read_tables(fingerprint)
except (FileNotFoundError, pd.errors.EmptyDataError):
    st.error("The saved results are missing or empty. Run the analysis below to prepare them.")
    st.code("python run_analysis.py ../tennis-sackmann-archive-main")
    st.stop()

if view == "Tournament results":
    st.header("How far do seeded players go?")
    data, scope = scope_controls(tables["historical_advancement"], "history")
    stage = st.selectbox("How far did players get?", ["Third round", "Fourth round", "Quarterfinal", "Champion"])
    rates = historical_rates(data)
    rates = rates.loc[rates.stage.eq(stage)]
    show_figure(plot_historical_advancement(rates, [stage]), "historical_advancement", scope,
                "The bars show the share of players in each seed group who reached this stage. "
                "Unseeded players were not given a seed; replacement seeds have numbers above 32 in the data. "
                "Results include advancement when an opponent withdrew, retired, or was defaulted.")
    st.info("Seeded players tend to be stronger, and their draw also keeps them apart early on. "
            "The simulations use the same players and strength estimates to explore how much the draw itself matters.")
    with st.expander("See the numbers"):
        show_table(rates.rename(columns={"tour":"Tour", "seed_group":"Seed group", "stage":"Stage", "n":"Player appearances", "percent":"Reached stage (%)"}))
        st.caption("Each player counts once for every tournament they entered.")

elif view == "How seeding changes the odds":
    st.header("What changes when we change the draw?")
    st.caption("We keep the same players and strength estimates, then compare three ways to arrange the draw. "
               "Seeds are assigned by player ranking. This gives us a consistent comparison, though individual tournaments may have used different seeding decisions.")
    data, scope = scope_controls(tables["simulation_probabilities"], "draw")
    c1,c2 = st.columns(2)
    metric = c1.selectbox("What would you like to compare?", ["win_title", "reach_r32"],
                         format_func={"win_title":"Winning the title", "reach_r32":"Reaching the third round"}.get)
    comparison = c2.selectbox("Compare draw rules", ["32-none", "32-16", "16-none"],
                             format_func={"32-none":"32 seeds vs no protection", "32-16":"32 seeds vs 16 seeds", "16-none":"16 seeds vs no protection"}.get)
    with st.expander("Try another way to estimate player strength"):
        model = st.selectbox("Player strength estimate", [FULL_MODEL, "Rank only"], format_func=model_name)
        st.caption("The main model combines rankings with Elo ratings, which summarize past match results overall and on the same court surface. "
                   "Choose Rankings only to see how the results change when we use rankings alone.")
    draw, baseline = comparison.split("-")
    effects = draw_effects(data, model, metric, draw, baseline)
    outcome = "Winning the title" if metric=="win_title" else "Reaching the third round"
    show_figure(plot_draw_effects(effects, f"{outcome} · {FORMATS[draw]} minus {FORMATS[baseline].lower()}"),
                "draw_effect", f"{scope}\n{model_name(model)}",
                "Bars show the average change in a player's chance, in percentage points. A positive value means a higher chance under the first draw rule. "
                "Players are grouped by their ranking position within the tournament. The lines show 95% intervals from resampling tournaments; "
                "they appear when more than one tournament is selected. These intervals describe differences across tournaments, with player strength estimates held fixed.")
    st.subheader("Compare the chances under all three rules")
    values = probability_table(data, model, metric).rename(columns={"tour":"Tour", "ranking_group":"Rank in tournament"})
    values["Tour"] = values.Tour.str.upper()
    show_table(values, 2)
    st.caption("Each percentage is the average chance for one player in that group. Each selected tournament counts equally. "
               f"We average over {10_000 if model==FULL_MODEL else 2_000:,} draws per tournament and rule. "
               "These estimates help us compare draw rules; real outcomes can also depend on factors outside the model.")
    with st.expander("How closely do predictions match actual results?"):
        predictions = tables["match_predictions"]
        events = data[["tour", "tournament_id"]].drop_duplicates()
        predictions = predictions.merge(events, on=["tour", "tournament_id"], validate="many_to_one")
        bins = calibration_bins(predictions, model)
        bins["Tour"] = bins.tour.str.upper()
        bins["Favorite's predicted chance"] = bins["bin"].map(lambda k:f"{50+10*k}–{60+10*k}%")
        bins["Average predicted chance (%)"] = bins.predicted*100
        bins["Actual wins (%)"] = bins.observed*100
        st.markdown("For each match, we take the player predicted to win—the **favorite**—and compare their estimated chance with the actual result.")
        st.caption("Matches are grouped by the favorite's predicted chance. For example, 50–60% includes matches where the model gave the favorite a chance in that range.")
        show_table(bins[["Tour","Favorite's predicted chance","Average predicted chance (%)","Actual wins (%)","n"]].rename(columns={"n":"Matches"}))
        st.caption("Closer predicted and actual percentages mean the estimates lined up better with results.")
        scores = model_scores(predictions).rename(columns={"tour":"Tour", "model":"Model", "n_test":"Matches", "accuracy_percent":"Accuracy (%)", "log_loss":"Log loss", "brier_score":"Brier score"})
        scores["Tour"] = scores.Tour.str.upper()
        scores["Model"] = scores.Model.map(model_name)
        show_table(scores, 3)
        st.caption("The models learned from 2002–2018 matches and were checked on the selected 2019–2025 tournaments. "
                   "Accuracy is the share of winners predicted correctly. Log loss and Brier score measure how well the predicted chances match outcomes; lower is better. "
                   "Changing the filters updates this comparison without retraining the models.")
    with st.expander("What happened when Grand Slams moved from 16 to 32 seeds?"):
        st.markdown("We focus on players ranked **17–32** because expanding from 16 to 32 seeds gives this group protection "
                    "from meeting other seeds in the first two rounds. The table compares how often they reached the third round "
                    "in actual tournaments and our simulations.")
        st.caption("Ranks here are positions among the players in each tournament. Actual seed assignments can differ, so this is an approximate comparison.")
        show_table(history_check_table(tables["results"], tours, model))
        st.caption("All four Grand Slams. Actual results: 1990–2000 and 2002–2025. Simulations: 2019–2025. "
                   "The year and tournament filters above do not change this table. Other changes between these periods may also have influenced the results.")

else:
    st.header("Follow a real or simulated tournament")
    sim = tables["simulation_probabilities"]
    c1,c2,c3 = st.columns(3)
    tour = c1.selectbox("Tour", tours, format_func=str.upper)
    available = sim.loc[sim.tour.eq(tour)]
    year = c2.selectbox("Year", sorted(available.year.unique().tolist(), reverse=True))
    slams = [s for s in SLAMS if s in available.loc[available.year.eq(year),"tournament"].unique()]
    tournament = c3.selectbox("Grand Slam", slams)
    event = available.loc[available.year.eq(year) & available.tournament.eq(tournament)]
    event_id = event.iloc[0].tournament_id
    kind = st.radio("Show", ["Actual results", "Simulated example"], horizontal=True)
    model = FULL_MODEL
    draw = "32"
    if kind=="Simulated example":
        c1,c2 = st.columns(2)
        draw = c1.selectbox("Draw rules", list(FORMATS), format_func=FORMATS.get)
        model = c2.selectbox("Player strength estimate", [FULL_MODEL, "Rank only"], format_func=model_name,
                             help="Elo ratings summarize past match results, both overall and on the same court surface.")
        counter_key = f"example_{tour}_{event_id}_{model}_{draw}"
        if counter_key not in st.session_state:
            st.session_state[counter_key] = 1
        if st.button("Generate another example"):
            st.session_state[counter_key] += 1
        example = st.session_state[counter_key]
        strengths = tables["bracket_strengths"]
        if strengths is not None:
            players = strengths.loc[strengths.tour.eq(tour) & strengths.tournament_id.eq(event_id) & strengths.model.eq(model)]
            bracket = simulate_bracket(players, draw, example)
        else:
            bracket = None
        scope = f"{tour.upper()} · {year} · {tournament}\n{FORMATS[draw]} · {model_name(model)} · Example {example}"
        note = "We simulate all 128 players and show the last 16 here. Numbers in square brackets are seeds assigned for this example, based on ranking. " \
               "The percentage below each winner is their chance of winning that match before it was simulated. " \
               "This is one possible outcome. The comparison charts use averages from thousands of draws."
    else:
        actual = tables["actual_bracket_matches"]
        bracket = actual_bracket(actual.loc[actual.tour.eq(tour) & actual.tournament_id.eq(event_id)]) if actual is not None else None
        scope = f"{tour.upper()} · {year} · {tournament}\nActual results · last 16"
        note = "These are the recorded matches, winners, and scores. Numbers in square brackets are tournament seeds. " \
               "RET means retirement, DEF means default, and W/O means walkover. " \
               "The match connections follow the results; their order on the page may differ from the official draw."
    if bracket is None:
        st.info("The bracket data is not ready yet. Run this command to prepare it.")
        st.code("python -m src.brackets ../tennis-sackmann-archive-main")
    else:
        champion = bracket["F"][0]["winner_name"]
        st.caption(f"{'Simulated' if kind=='Simulated example' else 'Actual'} champion: {champion}")
        show_figure(plot_bracket(bracket, f"{year} {tournament} · {kind.lower()}", simulated=kind=="Simulated example"),
                    "tournament_bracket", scope, note, bracket_view=True)
    with st.expander("See one player's chances under each draw rule"):
        st.caption("These chances are averaged over many draws. The first player shown is the highest-ranked player in this tournament.")
        data = event.loc[event.model.eq(model)]
        players = data[["player_id","player_name","entrant_rank"]].drop_duplicates().sort_values("entrant_rank").set_index("player_id")
        pid = st.selectbox("Player", players.index.tolist(), format_func=lambda k:f"{players.loc[k,'player_name']} · rank {players.loc[k,'entrant_rank']} in this tournament")
        selected = data.loc[data.player_id.eq(pid)]
        show_figure(plot_player_probabilities(selected), "player_chances", f"{tour.upper()} · {year} · {tournament}\n{model_name(model)}",
                    "Rank here means the player's position among this tournament's players, based on world ranking. "
                    "R64, R32, and R16 mean reaching the second, third, and fourth rounds. Final means reaching the final; Champion means winning the title.")
