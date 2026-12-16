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
    # ERD: the tables this page uses and how they connect.
    # Column types and row counts are read from the database, so the picture matches it.

    # Columns to draw for each table: (column, key). PK = primary key, FK = foreign key.
    _show = {
        "drivers": [("driverId", "PK"), ("forename", ""), ("surname", ""), ("code", ""),
                    ("nationality", ""), ("dob", "")],
        "races": [("raceId", "PK"), ("year", ""), ("round", ""), ("circuitId", ""),
                  ("name", ""), ("date", "")],
        "results": [("resultId", "PK"), ("raceId", "FK"), ("driverId", "FK"), ("statusId", "FK"),
                    ("constructorId", ""), ("grid", ""), ("positionOrder", ""),
                    ("points", ""), ("laps", "")],
        "lap_times": [("raceId", "PK, FK"), ("driverId", "PK, FK"), ("lap", "PK"),
                      ("position", ""), ("milliseconds", "")],
        "status": [("statusId", "PK"), ("status", "")],
    }
    # Each link is (parent table, child table, shared column): one parent row, many child rows.
    erd_links = [
        ("drivers", "results", "driverId"),
        ("races", "results", "raceId"),
        ("status", "results", "statusId"),
        ("drivers", "lap_times", "driverId"),
        ("races", "lap_times", "raceId"),
    ]
    _meaning = {
        "drivers": "One row per driver",
        "races": "One row per Grand Prix",
        "results": "One row per driver per race: grid slot, finishing order, points",
        "lap_times": "One row per driver per lap: the driver's position on that lap",
        "status": "Why a driver finished or stopped, such as Finished or Engine",
    }
    _plain_type = {"BIGINT": "int", "VARCHAR": "text", "DOUBLE": "decimal", "DATE": "date"}

    # What the database really holds
    _types = {}
    _column_count = {}
    for _table, _column, _type in con.execute(
        "SELECT table_name, column_name, data_type FROM information_schema.columns"
    ).fetchall():
        _types[(_table, _column)] = _plain_type.get(_type, _type.lower())
        _column_count[_table] = _column_count.get(_table, 0) + 1

    # Write the diagram in Mermaid, a text format that marimo and GitHub both draw
    _lines = [
        "%%{init: {'theme': 'base', 'themeVariables': {'mainBkg': '#fde3e1', "
        "'primaryColor': '#fde3e1', 'primaryTextColor': '#1a1a1a', "
        "'primaryBorderColor': '#e10600', 'lineColor': '#555555', "
        "'tertiaryColor': '#ffffff', 'edgeLabelBackground': '#ffffff', "
        "'attributeBackgroundColorOdd': '#ffffff', "
        "'attributeBackgroundColorEven': '#f4f4f4'}}}%%",
        "erDiagram",
    ]
    for _parent, _child, _column in erd_links:
        _lines.append(f"    {_parent} ||--o{{ {_child} : {_column}")
    for _table, _columns in _show.items():
        _lines.append(f"    {_table} {{")
        for _column, _key in _columns:
            _lines.append(f"        {_types[(_table, _column)]} {_column} {_key}")
        _lines.append("    }")
    erd_source = "\n".join(_lines)

    def md_table(headers, rows):
        """Turn a list of rows into a markdown table."""
        lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
        for row in rows:
            cells = []
            for value in row:
                cells.append(str(value))
            lines.append("| " + " | ".join(cells) + " |")
        return "\n".join(lines)

    # One row per table for the plain-English guide under the diagram
    _guide = []
    for _table, _columns in _show.items():
        _rows = con.execute(f"SELECT count(*) FROM {_table}").fetchone()[0]  # table names come from the list above, never from the user
        _guide.append([
            f"`{_table}`", _meaning[_table], f"{_rows:,}",
            f"{len(_columns)} of {_column_count[_table]}",
        ])

    mo.vstack([
        mo.md("## The data: tables and how they connect"),
        mo.md(
            "Five tables from the Kaggle F1 files. A line means the two tables share an ID column, "
            "and the fork on the `results` and `lap_times` end means *many*: one driver has many "
            "results, and one race has many lap times. **PK** is the column that identifies a row, "
            "and **FK** is a column that points at a row in another table. "
            "If you use the SQL option above, these are the names to use."
        ),
        mo.mermaid(erd_source),
        mo.md(md_table(["Table", "One row is", "Rows", "Columns shown"], _guide)),
        mo.md(
            "`races.circuitId` and `results.constructorId` are IDs of circuits and teams. "
            "Those lookup tables are not loaded here, so they appear as plain columns."
        ),
        mo.accordion({"Diagram source (paste into the README)": mo.md(f"```\n{erd_source}\n```")}),
    ])
    return erd_links, erd_source, md_table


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
def _(mo):
    mo.md("""
    ## Why these numbers are correct

    Every number on this page comes from five public CSV files
    ([Kaggle F1 dataset](https://www.kaggle.com/datasets/atharvranjan/formula-1-world-championship-1950-present))
    that `db/build.py` loads into the database. I trust the numbers for four reasons,
    and this page re-checks each one every time it opens.
    A ✓ means two different methods gave the same answer. A ✗ would mean the data or a query is wrong.

    1. **Nothing was lost when loading.** Each file has as many rows as its database table.
    2. **Joins do not drop or repeat rows.** Every result points to exactly one driver, race and status,
       so joining tables leaves the row count unchanged.
    3. **The headline answer matches a second method.** SQL says who has the most wins,
       and a plain Python loop over the raw file counts it again.
    4. **The numbers for your choices match too.** The lap rows for the race you picked and the
       three averages in "Predict a finish" are recounted from the raw files.

    The AI search shows the SQL it wrote, so you can read how an answer was found.
    The checks below cover the tables, the joins and the sections above, not every question the AI could be asked.
    The finishing position in "Predict a finish" is an estimate, not a fact:
    the checks prove its averages are calculated correctly, and that section shows how far off it has been.
    """)
    return


@app.cell
def _(DB_DIR, con, csv, erd_links, md_table, mo):
    static_results = []  # one True or False for every check in this cell

    # Check 1: count the rows in each file with Python and in each table with SQL
    _rows1 = []
    for _name in ["drivers", "races", "results", "status", "lap_times"]:
        _in_file = 0
        with open(DB_DIR / "data" / f"{_name}.csv", newline="", encoding="utf-8") as _f:
            for _line in csv.reader(_f):
                _in_file += 1
        _in_file -= 1  # the first line is the header, not data
        _in_db = con.execute(f"SELECT count(*) FROM {_name}").fetchone()[0]  # table names come from the list above, never from the user
        static_results.append(_in_file == _in_db)
        _rows1.append([f"`{_name}.csv`", f"{_in_file:,}", f"{_in_db:,}", "✓" if _in_file == _in_db else "✗"])

    # Check 2: count a table's rows before and after joining it to its parent table
    _rows2 = []
    for _parent, _child, _column in erd_links:
        _before = con.execute(f"SELECT count(*) FROM {_child}").fetchone()[0]
        _after = con.execute(
            f"SELECT count(*) FROM {_child} c JOIN {_parent} p ON c.{_column} = p.{_column}"
        ).fetchone()[0]
        static_results.append(_before == _after)
        _rows2.append([
            f"`{_child}` joined to `{_parent}` on `{_column}`",
            f"{_before:,}", f"{_after:,}", "0" if _after == _before else f"{_after - _before:+,}",
            "✓" if _before == _after else "✗",
        ])

    # Check 3: who has the most wins? A win is a result with positionOrder = 1.
    # First with a Python loop over the raw files ...
    _wins = {}
    with open(DB_DIR / "data" / "results.csv", newline="", encoding="utf-8") as _f:
        for _row in csv.DictReader(_f):
            if _row["positionOrder"] == "1":
                _wins[_row["driverId"]] = _wins.get(_row["driverId"], 0) + 1
    _best_id = ""
    _best = 0
    for _driver_id, _count in _wins.items():
        if _count > _best:
            _best_id = _driver_id
            _best = _count
    _py_name = ""
    with open(DB_DIR / "data" / "drivers.csv", newline="", encoding="utf-8") as _f:
        for _row in csv.DictReader(_f):
            if _row["driverId"] == _best_id:
                _py_name = _row["forename"] + " " + _row["surname"]
    # ... then with the SQL join of results and drivers
    _sql_name, _sql_wins = con.execute("""
        SELECT d.forename || ' ' || d.surname, count(*) AS wins
        FROM results r JOIN drivers d ON r.driverId = d.driverId
        WHERE r.positionOrder = 1
        GROUP BY d.driverId, d.forename, d.surname
        ORDER BY wins DESC LIMIT 1
    """).fetchone()
    _agree = _sql_name == _py_name and _sql_wins == _best
    static_results.append(_agree)
    _rows3 = [
        ["SQL: join of `results` and `drivers`", _sql_name, _sql_wins],
        ["Python: loop over `results.csv` and `drivers.csv`", _py_name, _best],
    ]
    # Some early races list two winners (a shared car). The file credits both drivers.
    _shared, _first_year, _last_year = con.execute("""
        SELECT count(*), min(year), max(year) FROM races
        WHERE raceId IN (SELECT raceId FROM results WHERE positionOrder = 1
                         GROUP BY raceId HAVING count(*) > 1)
    """).fetchone()

    mo.vstack([
        mo.md("### Check 1: the database holds every row in the files"),
        mo.md(md_table(["File", "Rows in the file (Python)", "Rows in the table (SQL)", "Agree"], _rows1)),
        mo.md("### Check 2: joins keep every row"),
        mo.md(md_table(
            ["Join", "Rows before", "Rows after", "Change", "Agree"], _rows2
        )),
        mo.md("### Check 3: the most wins, counted two ways"),
        mo.md(md_table(["Method", "Driver with most wins", "Wins"], _rows3)),
        mo.md(
            f"Agree: **{'✓' if _agree else '✗'}**. "
            f"The data credits a win to every driver with `positionOrder = 1`. "
            f"{_shared} races ({_first_year} to {_last_year}) have two such drivers because a car was shared, "
            f"so both drivers get the win in these counts."
        ),
    ])
    return (static_results,)


@app.cell
def _(DB_DIR, con, csv, md_table, mo, race_pick):
    # Check 4: lap rows for the race picked in "Race story"
    _in_file = 0
    with open(DB_DIR / "data" / "lap_times.csv", newline="", encoding="utf-8") as _f:
        _reader = csv.reader(_f)
        _race_column = next(_reader).index("raceId")
        for _row in _reader:
            if _row[_race_column] == str(race_pick.value):
                _in_file += 1
    _in_db = con.execute(
        "SELECT count(*) FROM lap_times WHERE raceId = ?", [race_pick.value]
    ).fetchone()[0]
    race_results = [_in_file == _in_db]
    mo.vstack([
        mo.md("### Check 4: the race you picked in Race story"),
        mo.md(md_table(
            ["Race", "Lap rows in the file (Python)", "Lap rows in the table (SQL)", "Agree"],
            [[race_pick.selected_key, f"{_in_file:,}", f"{_in_db:,}", "✓" if race_results[0] else "✗"]],
        )),
        mo.md("The chart plots these rows, and Check 2 shows the join to `drivers` keeps all of them."),
    ])
    return (race_results,)


@app.cell
def _(DB_DIR, csv, driver_pick, grid_pick, history, md_table, mo, track_pick):
    # Check 5: rebuild the three averages in "Predict a finish" from the raw files.
    # Same rules as the page: the driver must have started (grid above 0) and been classified
    # (Finished, Lapped or "+n Laps"), and a driver's first race is left out
    # because there are no earlier races to average over.
    _status = {}
    with open(DB_DIR / "data" / "status.csv", newline="", encoding="utf-8") as _f:
        for _row in csv.DictReader(_f):
            _status[_row["statusId"]] = _row["status"]
    _race_info = {}  # raceId -> (date, circuitId)
    with open(DB_DIR / "data" / "races.csv", newline="", encoding="utf-8") as _f:
        for _row in csv.DictReader(_f):
            _race_info[_row["raceId"]] = (_row["date"], _row["circuitId"])
    _by_driver = {}  # driverId -> list of (date, grid, circuitId, finish)
    with open(DB_DIR / "data" / "results.csv", newline="", encoding="utf-8") as _f:
        for _row in csv.DictReader(_f):
            _text = _status[_row["statusId"]]
            _classified = _text in ("Finished", "Lapped") or (_text.startswith("+") and "Lap" in _text)
            if int(_row["grid"]) > 0 and _classified:
                _date, _circuit = _race_info[_row["raceId"]]
                if _row["driverId"] not in _by_driver:
                    _by_driver[_row["driverId"]] = []
                _by_driver[_row["driverId"]].append(
                    (_date, int(_row["grid"]), _circuit, int(_row["positionOrder"]))
                )

    _from_grid = []   # finishes from the picked starting position, all drivers
    _mine = []        # the picked driver's races, oldest first
    for _driver_id, _races in _by_driver.items():
        _races.sort()
        for _race in _races[1:]:
            if _race[1] == grid_pick.value:
                _from_grid.append(_race[3])
        if _driver_id == str(driver_pick.value):
            _mine = _races[1:]
    _last20 = []
    for _race in _mine[-20:]:
        _last20.append(_race[3])
    _at_track = []
    for _race in _mine:
        if _race[2] == str(track_pick.value):
            _at_track.append(_race[3])
    _python = {
        "Driver": _last20,
        "Starting position": _from_grid,
        "Driver at this track": _at_track,
    }

    # What the page shows: the same three groups, taken from the SQL results in `history`
    _history_mine = history[history["driverId"] == driver_pick.value].sort_values("date")
    _sql = {
        "Driver": _history_mine.tail(20)["finish"],
        "Starting position": history[history["grid"] == grid_pick.value]["finish"],
        "Driver at this track": _history_mine[_history_mine["circuitId"] == track_pick.value]["finish"],
    }

    predict_results = []
    _rows5 = []
    for _factor in _python:
        _py_list = _python[_factor]
        _sql_list = _sql[_factor]
        _py_avg = sum(_py_list) / len(_py_list) if _py_list else None
        _sql_avg = float(_sql_list.mean()) if len(_sql_list) else None
        if _py_avg is None or _sql_avg is None:
            _same = _py_avg is None and _sql_avg is None
        else:
            _same = abs(_py_avg - _sql_avg) < 1e-9 and len(_py_list) == len(_sql_list)
        predict_results.append(_same)
        _rows5.append([
            _factor,
            "none" if _sql_avg is None else f"{_sql_avg:.2f}", len(_sql_list),
            "none" if _py_avg is None else f"{_py_avg:.2f}", len(_py_list),
            "✓" if _same else "✗",
        ])
    mo.vstack([
        mo.md("### Check 5: the averages you picked in Predict a finish"),
        mo.md(md_table(
            ["Average finish of", "Page (SQL)", "Races", "Recounted (Python)", "Races", "Agree"], _rows5
        )),
    ])
    return (predict_results,)


@app.cell
def _(mo, predict_results, race_results, static_results):
    _all = static_results + race_results + predict_results
    _failed = 0
    for _ok in _all:
        if not _ok:
            _failed += 1
    if _failed == 0:
        _out = mo.callout(
            mo.md(f"**All {len(_all)} checks agree.** The numbers above match a second method."),
            kind="success",
        )
    else:
        _out = mo.callout(
            mo.md(f"**{_failed} of {len(_all)} checks disagree.** Do not trust the numbers above until this is fixed."),
            kind="danger",
        )
    _out
    return


if __name__ == "__main__":
    app.run()