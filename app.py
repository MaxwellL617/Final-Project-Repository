import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import csv
    import os
    from collections import Counter
    from pathlib import Path

    import altair as alt
    import duckdb
    import marimo as mo
    import requests
    from sklearn.linear_model import LinearRegression

    DB_DIR = Path(__file__).parent / "db"
    con = duckdb.connect(
        str(DB_DIR / "database.duckdb"),
        read_only=True,
        config={"enable_external_access": False},
    )
    return (
        Counter,
        DB_DIR,
        LinearRegression,
        alt,
        con,
        csv,
        duckdb,
        mo,
        os,
        requests,
    )


@app.cell
def _(mo):
    mo.md("""
    # F1 Data Explorer
    Ask about Formula 1 history, replay a race, or estimate a finishing position.
    Data: [Formula 1 World Championship (Kaggle)](https://www.kaggle.com/datasets/atharvranjan/formula-1-world-championship-1950-present)
    """)
    return


@app.cell
def _(con, duckdb, os, requests):
    def question_to_sql(question):
        """AI step: turn a plain-English question into one DuckDB query."""
        schema = con.execute(
            "SELECT table_name, string_agg(column_name || ' ' || data_type, ', ') "
            "FROM information_schema.columns GROUP BY table_name"
        ).fetchall()
        prompt = (
            "Write one DuckDB SELECT query answering the user's question. "
            "Reply with SQL only. A win is results.positionOrder = 1. "
            "Show driver names, not ids. Tables:\n"
            + "\n".join(f"{t}({c})" for t, c in schema)
        )
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
            json={
                "model": os.environ.get("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": question},
                ],
            },
            timeout=60,
        )
        if not response.ok:
            raise RuntimeError(f"OpenRouter {response.status_code}: {response.text}")
        text = response.json()["choices"][0]["message"]["content"]
        return text.replace("```sql", "").replace("```", "").strip()

    def run_select(sql):
        """Run a single read-only SELECT and return at most 200 rows."""
        statements = duckdb.extract_statements(sql)
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise ValueError("Only a single SELECT query is allowed.")
        return con.execute(statements[0]).fetch_df().head(200)


    return question_to_sql, run_select


@app.cell
def _(mo):
    mode = mo.ui.radio(["AI question", "SQL"], value="AI question", inline=True)
    query_box = mo.ui.text_area(
        placeholder="Who has won the most races ever?", full_width=True
    ).form(submit_button_label="Search")
    mo.vstack([mo.md("## Search"), mode, query_box])
    return mode, query_box


@app.cell
def _(mo, mode, query_box, question_to_sql, run_select):
    mo.stop(not query_box.value)
    try:
        _sql = (
            question_to_sql(query_box.value)
            if mode.value == "AI question"
            else query_box.value
        )
        _out = mo.vstack([mo.md(f"```sql\n{_sql}\n```"), mo.ui.table(run_select(_sql))])
    except Exception as error:
        _out = mo.callout(f"That search did not work: {error}", kind="danger")
    _out
    return


@app.cell
def _(con, mo):
    _races = con.execute("""
        SELECT year || ' ' || name, raceId FROM races
        WHERE raceId IN (SELECT raceId FROM lap_times)
        ORDER BY date DESC
    """).fetchall()
    race_pick = mo.ui.dropdown(dict(_races), value=_races[0][0], label="Race", searchable=True)
    mo.vstack([mo.md("## Race story"), race_pick])
    return (race_pick,)


@app.cell
def _(alt, con, mo, race_pick):
    _laps = con.execute("""
        SELECT d.forename || ' ' || d.surname AS driver, l.lap, l.position
        FROM lap_times l
        JOIN drivers d ON l.driverId = d.driverId
        WHERE l.raceId = ?
        ORDER BY l.lap
    """, [race_pick.value]).fetch_df()
    _pick = alt.selection_point(fields=["driver"], bind="legend")
    mo.ui.altair_chart(
        alt.Chart(_laps)
        .mark_line()
        .encode(
            x="lap:Q",
            y=alt.Y("position:Q", scale=alt.Scale(reverse=True)),
            color="driver:N",
            opacity=alt.condition(_pick, alt.value(1), alt.value(0.1)),
            tooltip=["driver", "lap", "position"],
        )
        .add_params(_pick)
        .properties(width="container", height=420),
        chart_selection=False,
        legend_selection=False,
    )
    return


@app.cell
def _(LinearRegression, con):
    # One row per classified finish, with averages from EARLIER races only
    history = con.execute("""
        WITH finishes AS (
            SELECT r.driverId, ra.circuitId, ra.date, ra.year, r.grid,
                   r.positionOrder AS finish
            FROM results r
            JOIN races ra ON r.raceId = ra.raceId
            JOIN status s ON r.statusId = s.statusId
            WHERE r.grid > 0
              AND (s.status IN ('Finished', 'Lapped') OR s.status LIKE '+%Lap%')
        )
        SELECT *,
            avg(finish) OVER (PARTITION BY driverId ORDER BY date
                ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) AS form,
            avg(finish) OVER (PARTITION BY driverId, circuitId ORDER BY date
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS track_form
        FROM finishes
    """).fetch_df().dropna(subset=["form"])
    history["track_form"] = history["track_form"].fillna(history["form"])

    _features = ["grid", "form", "track_form"]
    _cutoff = history["year"].max() - 2
    _train = history[history["year"] < _cutoff]
    _test = history[history["year"] >= _cutoff]
    model = LinearRegression().fit(_train[_features], _train["finish"])
    model_error = (model.predict(_test[_features]) - _test["finish"]).abs().mean()
    grid_error = (_test["grid"] - _test["finish"]).abs().mean()
    return grid_error, history, model, model_error


@app.cell
def _(con, mo):
    _drivers = con.execute("""
        SELECT d.forename || ' ' || d.surname, d.driverId
        FROM drivers d JOIN results r ON d.driverId = r.driverId
        JOIN races ra ON r.raceId = ra.raceId
        GROUP BY ALL ORDER BY max(ra.date) DESC, 1
    """).fetchall()
    _tracks = con.execute("""
        SELECT arg_max(name, date) || ' (circuit ' || circuitId || ')', circuitId
        FROM races GROUP BY circuitId ORDER BY 1
    """).fetchall()
    driver_pick = mo.ui.dropdown(dict(_drivers), value=_drivers[0][0], label="Driver", searchable=True)
    track_pick = mo.ui.dropdown(dict(_tracks), value=_tracks[0][0], label="Track", searchable=True)
    grid_pick = mo.ui.slider(1, 22, value=5, label="Starting position", show_value=True)
    weights = mo.ui.dictionary({
        "Driver": mo.ui.slider(0, 10, value=4, show_value=True),
        "Starting position": mo.ui.slider(0, 10, value=4, show_value=True),
        "Driver at this track": mo.ui.slider(0, 10, value=2, show_value=True),
    })
    mo.vstack([mo.md("## Predict a finish"), driver_pick, track_pick, grid_pick,
               mo.md("**Weights**"), weights])
    return driver_pick, grid_pick, track_pick, weights


@app.cell
def _(
    Counter,
    driver_pick,
    grid_error,
    grid_pick,
    history,
    mo,
    model,
    model_error,
    track_pick,
    weights,
):
    _mine = history[history["driverId"] == driver_pick.value].sort_values("date")
    _sets = {
        "Driver": _mine.tail(20)["finish"],
        "Starting position": history[history["grid"] == grid_pick.value]["finish"],
        "Driver at this track": _mine[_mine["circuitId"] == track_pick.value]["finish"],
    }
    mo.stop(_mine.empty, mo.md("Not enough history for this driver."))

    _rows = [
        {"factor": k, "average finish": round(float(v.mean()), 2) if len(v) else None, "races": len(v)}
        for k, v in _sets.items()
    ]
    _used = {k: v for k, v in _sets.items() if len(v) and weights.value[k]}
    _total = sum(weights.value[k] for k in _used)
    _weighted = (
        sum(v.mean() * weights.value[k] for k, v in _used.items()) / _total
        if _total else float("nan")
    )
    _form = _sets["Driver"].mean()
    _at_track = _sets["Driver at this track"]
    _regression = model.predict(
        history.head(1)[["grid", "form", "track_form"]].assign(
            grid=grid_pick.value,
            form=_form,
            track_form=_at_track.mean() if len(_at_track) else _form,
        )
    )[0]
    _similar = Counter(_mine[_mine["grid"] == grid_pick.value]["finish"])
    _usual = (
        f"P{_similar.most_common(1)[0][0]} ({sum(_similar.values())} past starts)"
        if _similar else "no past starts from this position"
    )
    mo.vstack([
        mo.ui.table(_rows, selection=None),
        mo.md(f"""
    - **Weighted average:** {_weighted:.1f}
    - **Linear regression:** {_regression:.1f}
    - **Driver's most frequent finish from P{grid_pick.value}:** {_usual}

    Retirements are left out, so these assume the driver finishes.
    On recent races the model was off by {model_error:.2f} places on average
    (guessing "finish = start": {grid_error:.2f}).
    """),
    ])
    return


@app.cell
def _(DB_DIR, con, csv, mo):
    # Check: recount the most wins with a plain Python loop and compare with SQL
    _wins = {}
    with open(DB_DIR / "data" / "results.csv", newline="", encoding="utf-8") as _f:
        for _row in csv.DictReader(_f):
            if _row["positionOrder"] == "1":
                _wins[_row["driverId"]] = _wins.get(_row["driverId"], 0) + 1
    _name, _count = con.execute("""
        SELECT d.surname, count(*) AS wins
        FROM results r JOIN drivers d ON r.driverId = d.driverId
        WHERE r.positionOrder = 1
        GROUP BY d.driverId, d.surname ORDER BY wins DESC LIMIT 1
    """).fetchone()
    #mo.md(f"**Check:** SQL says {_name} has {_count} wins; the Python loop says "
          #f"{max(_wins.values())}. Agree: **{_count == max(_wins.values())}**")
    return


if __name__ == "__main__":
    app.run()
