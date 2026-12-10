F1 data visualization and Predictor

The Plan:

A basic F1 interface with historical and present-day data to get race stats or predictions

Who is this for?: This is for enthusiasts of Formula 1 racing who, either before or during races, can easily query out information and stats about certain drivers, tracks, or situations that arise and see how unique or common they are. My friend Walker is an F1 fan, and he will test it when it is completed.
It will be a basic layout with a query bar on the top for basic AI queries or raw SQL if that is preferred, with an additional table schematic showing all of the tables in the data frame.
I am going to use https://www.kaggle.com/datasets/atharvranjan/formula-1-world-championship-1950-present for my dataset, utilising the tables for drivers, results, and races as at least the three tables I am going to use
I plan to connect drivers to results through driverId and results to races through raceID; this gives me the ability to see who has won where and how often and by how much, as well as do additional calculations and formulas and graphs and visualizations
The AI step is that I want to have a header search bar at the top or as part of the program where AI will go through custom-made preexisting saved views or will itself do queries based on a natural language query. Example: "Who has won the most races ever?" AI response: "Lewis Hamilton, based on 'x' number of entries in the races"
There will be a toggle on the search bar at the top that says "SQL" or "AI Query" for whether the user wants to just ask ai or wants to do the query themselves
There will also be an additional toggle that allows the user to choose whether they want a table result, a natural language result, or a single row of a table as a result depending on the type of query.
The AI step of converting natural language into an SQL query allows anyone who is not as technical to do a query quickly and get information back to them while still allowing those who prefer to get an exact response under specific variables or clauses to toggle on a natural SQL query.

## How to use it

1. Open this folder in a terminal.
2. `uv sync`
3. `uv run marimo run <your-notebook>.py`, with the path to your notebook in place of `<your-notebook>.py`, angle brackets included.
