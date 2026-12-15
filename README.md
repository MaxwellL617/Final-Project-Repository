# F1 Data Visualization and Predictor

## The Plan

A basic F1 interface with historical and present-day data to get race stats or predictions

1. **Who is this for?** This is for enthusiasts of Formula 1 racing who, either before or during races, can easily query out information and stats about certain drivers, tracks, or situations that arise and see how unique or common they are. My friend Walker is an F1 fan, and he will test it when it is completed.
2. It will be a basic layout with a query bar on the top for basic AI queries or raw SQL if that is preferred, with an additional table schematic showing all of the tables in the data frame.
3. I am going to use https://www.kaggle.com/datasets/atharvranjan/formula-1-world-championship-1950-present for my dataset, utilising the tables for drivers, results, and races as at least the three tables I am going to use.
4. I plan to connect drivers to results through driverId and results to races through raceId; this gives me the ability to see who has won where and how often and by how much, as well as do additional calculations and formulas and graphs and visualizations.
5. The AI step is that I want to have a header search bar at the top or as part of the program where AI will go through custom-made preexisting saved views or will itself do queries based on a natural language query. Example: "Who has won the most races ever?" AI response: "Lewis Hamilton, based on 'x' number of entries in the races."
6. There will be a toggle on the search bar at the top that says "SQL" or "AI Query" for whether the user wants to just ask AI or wants to do the query themselves.
7. There will also be an additional toggle that allows the user to choose whether they want a table result, a natural language result, or a single row of a table as a result depending on the type of query.
8. The AI step of converting natural language into an SQL query allows anyone who is not as technical to do a query quickly and get information back to them while still allowing those who prefer to get an exact response under specific variables or clauses to toggle on a natural SQL query.
9. Fans are able to log on, and in simple English their query is converted into an SQL query where they can then adapt the query in multiple iterations if they are able to do so, which would produce slightly different results instead of generating a slightly new query.
10. A query might have the top 5 drivers. When it gets the results, the user might actually want the top 10 drivers, so they have the ability to go in and just copy the SQL from the native language, paste it back into the program, and change one value, and if they want the top 50 after that, it is as simple as changing a 5 to a 50.

### What changed from the plan

The plan above is kept as originally committed. While building, these things changed:

- **Built as planned:** the AI Question / SQL toggle, where the AI turns a plain-English question into a SQL query that the user can read, copy and edit.
- **Not built:** user login, and the table / natural-language / single-row result toggle. Results are shown as a table.
- **Added:** a **Race story** chart (lap-by-lap positions for any race) and a **Predict a finish** tool (see section 7).
- **Tables:** besides drivers, results and races, the product also uses [list any others, such as circuits and lap times — edit to match `db/build.py`].

## 2. How to use it

- **Product:** https://final-project-repository.onrender.com/ (on the free plan it sleeps when idle, so the first visit can take about a minute to wake up)
- **Walkthrough video:** [add the WebEx link here before submitting]
- **Run it locally if needed:** `uv run marimo run app.py`

For an F1 fan. Type a question in plain English, such as "who has won the most races ever?", and the app shows the SQL it wrote and the answer table. Pick a race to see how positions changed lap by lap, or pick a driver, track and starting position to get an estimated finish.

**Data source:** [Formula 1 World Championship (1950–2026)](https://www.kaggle.com/datasets/atharvranjan/formula-1-world-championship-1950-present) by Atharv Ranjan, CC0 Public Domain. Underlying data via the Jolpica-F1 API and FastF1.

## 3. The person who tried it

[Fill in after Walker tests it: who he is (a friend who follows F1), what he did with the app, and the questions he asked. Then add one line on what you changed afterward.]

## 4. How I know these numbers are right

The check cell at the bottom of the notebook ([app.py, cell link]) takes one number the product shows, Lewis Hamilton's total race wins, and computes it a second way. The SQL query counts rows in `results` where `positionOrder = 1` joined to `drivers`. The Python check [describe: loops over / filters the raw data with polars] and counts the same wins. The cell prints both numbers and whether they agree. On the live app: SQL says 106, the Python loop says 106, and they agree.

## 5. My SQL join and my AI step

**The SQL join** ([app.py, cell link]):

```sql
SELECT d.forename || ' ' || d.surname AS driver, COUNT(*) AS wins
FROM results r
JOIN drivers d ON r.driverId = d.driverId
WHERE r.positionOrder = 1
GROUP BY d.driverId, d.forename, d.surname
ORDER BY wins DESC
LIMIT 1;
```

`results` has one row per driver per race, and it stores only a driver ID. The join matches each result to a driver's name through `driverId`, so the answer shows "Lewis Hamilton" instead of a number. `positionOrder = 1` keeps only wins, and `GROUP BY` with `COUNT(*)` adds them up per driver.

**The AI step** (`question_to_sql`, [app.py, cell link]): the function reads the database's table and column names, sends them with the user's question to a model through OpenRouter, and asks for one DuckDB SELECT query. It strips any code fences and returns the SQL. A second function, `run_select`, only runs the query if it is a single SELECT statement and returns at most 200 rows, so a question can't change or delete data.

**Why the product needs the AI step:** most F1 fans don't know SQL. Without it, they could only use the dropdowns I built. With it, they can ask any question the data can answer, and because the SQL is shown, they can copy it, change a number (top 5 to top 10), and run it again.

## 6. The verification question

**An AI output I did not accept as-is:** [Choose one and fill in. A good one: the AI step first failed on Render with a 404 from OpenRouter. The cause was the model name. My code defaulted to `openai/gpt-4o-mini`, which the course key's guardrail blocks. I did not guess at other models. I queried OpenRouter with the key, which showed that the only allowed model is `deepseek/deepseek-v4.1-flash-1017`, then set `OPENROUTER_MODEL` to it in Render's environment settings and confirmed the AI search returned results. Add the commit or cell link here.]

**How I checked the AI's SQL:** [Add one or two lines: e.g. you read the generated query for "most wins ever", and compared the answer (Hamilton, 106) with the Python check in section 4.]

## 7. Going further

- **Race story:** a chart of every driver's position lap by lap for a chosen race.
- **Predict a finish:** choose a driver, a track and a starting position. The app combines three averages (the driver's overall finish, the finish from that starting position, and the driver's finish at that track), with weights the user can change, and also shows a linear regression estimate and the driver's most frequent finish from that grid slot. Retired drivers are left out of the averages. On recent races, the model was off by 2.47 places on average, compared with 2.62 for guessing "finish = start". The improvement is small, and I've noted it as a limit.
- **Natural-language-to-SQL with a safety check:** only single SELECT queries run.
- **Not finished:** [list anything you tried and dropped, such as login or the natural-language result toggle].
