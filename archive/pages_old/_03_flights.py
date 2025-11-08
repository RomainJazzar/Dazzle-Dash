import os
from functools import lru_cache
from pathlib import Path

import dash
from dash import html, dcc, callback, Output, Input, no_update
import polars as pl
import plotly.express as px

dash.register_page(
    __name__,
    path="/flights",
    name="Flights",
    title="Dazzle Dash · Flights",
)

# ---------- Paths ----------
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
AIRLINES = DATA / "airlines.csv"
AIRPORTS = DATA / "airports.csv"
FLIGHTS = DATA / "flights.csv"

MAX_ROWS = int(os.getenv("DAZZLE_MAX_ROWS", "0")) or None   # set env for speed if needed


# ---------- Data Loaders (Polars, lazy, safe) ----------
@lru_cache(maxsize=1)
def load_flights() -> pl.DataFrame:
    \"\"Load & prepare flights joined to airlines & airports with minimal columns.\"\"
    if not (AIRLINES.exists() and AIRPORTS.exists() and FLIGHTS.exists()):
        raise FileNotFoundError(
            "Missing CSVs. Expect data/airlines.csv, data/airports.csv, data/flights.csv"
        )

    flights = pl.scan_csv(FLIGHTS)

    airlines = (
        pl.scan_csv(AIRLINES)
        .rename({\"IATA_CODE\": \"AIRLINE\", \"AIRLINE\": \"AIRLINE_NAME\"})
        .select([\"AIRLINE\", \"AIRLINE_NAME\"])
    )

    airports_o = (
        pl.scan_csv(AIRPORTS)
        .rename({\"IATA_CODE\": \"ORIGIN_AIRPORT\", \"CITY\": \"ORIGIN_CITY\"})
        .select([\"ORIGIN_AIRPORT\", \"ORIGIN_CITY\"])
    )

    airports_d = (
        pl.scan_csv(AIRPORTS)
        .rename({\"IATA_CODE\": \"DESTINATION_AIRPORT\", \"CITY\": \"DEST_CITY\"})
        .select([\"DESTINATION_AIRPORT\", \"DEST_CITY\"])
    )

    lazy = (
        flights
        .with_columns(
            [
                pl.col(\"SCHEDULED_DEPARTURE\")
                .cast(pl.Utf8, strict=False)
                .str.zfill(4)
                .str.slice(0, 2)
                .cast(pl.Int32, strict=False)
                .alias(\"HOUR\"),
                pl.col(\"DAY_OF_WEEK\").cast(pl.Int32, strict=False).alias(\"WEEKDAY\"),
                pl.col(\"DEPARTURE_DELAY\").cast(pl.Float64, strict=False),
            ]
        )
        .join(airlines, on=\"AIRLINE\", how=\"left\")
        .join(airports_o, on=\"ORIGIN_AIRPORT\", how=\"left\")
        .join(airports_d, on=\"DESTINATION_AIRPORT\", how=\"left\")
        .with_columns(
            (pl.col(\"ORIGIN_AIRPORT\") + \"-\" + pl.col(\"DESTINATION_AIRPORT\")).alias(\"ROUTE\")
        )
        .select(
            [
                \"AIRLINE\",
                \"AIRLINE_NAME\",
                \"ORIGIN_AIRPORT\",
                \"DESTINATION_AIRPORT\",
                \"ORIGIN_CITY\",
                \"DEST_CITY\",
                \"ROUTE\",
                \"DEPARTURE_DELAY\",
                \"HOUR\",
                \"WEEKDAY\",
            ]
        )
    )

    if MAX_ROWS:
        lazy = lazy.limit(MAX_ROWS)

    return lazy.collect(streaming=True)


def carrier_delay_df() -> pl.DataFrame:
    df = load_flights()
    return (
        df.group_by(\"AIRLINE_NAME\")
        .agg(
            pl.col(\"DEPARTURE_DELAY\").mean().alias(\"avg_dep_delay\"),
            pl.len().alias(\"n_flights\"),
        )
        .sort(\"avg_dep_delay\", descending=True)
        .fill_null(0.0)
        .drop_nulls(\"AIRLINE_NAME\")
    )


def route_volume_df(top_n: int = 20) -> pl.DataFrame:
    df = load_flights()
    return (
        df.group_by(\"ROUTE\")
        .agg(pl.len().alias(\"flights\"))
        .sort(\"flights\", descending=True)
        .head(top_n)
    )


def hour_weekday_df() -> pl.DataFrame:
    df = load_flights()
    return (
        df.group_by([\"WEEKDAY\", \"HOUR\"])
        .agg(pl.len().alias(\"flights\"))
        .sort([\"WEEKDAY\", \"HOUR\"])
    )


layout = html.Div(
    [
        html.H2(\"2015 US Flights — Quick Insights\"),
        html.P(
            \"Three simple views: average departure delay by airline, busiest routes, and volume heatmap by hour × weekday.\"
        ),
        html.Div(
            [
                html.Label(\"Top N routes\"),
                dcc.Slider(
                    id=\"topn\", min=5, max=30, step=1, value=20,
                    marks={5: \"5\", 10: \"10\", 20: \"20\", 30: \"30\"},
                ),
            ],
            className=\"control\",
        ),
        dcc.Loading(dcc.Graph(id=\"carrier-bar\"), type=\"dot\"),
        html.Div(
            [
                dcc.Loading(dcc.Graph(id=\"routes-bar\"), type=\"dot\"),
                dcc.Loading(dcc.Graph(id=\"heat-hw\"), type=\"dot\"),
            ],
            className=\"grid-2\",
        ),
        html.Div(id=\"flights-notes\", className=\"notes\"),
    ],
    className=\"page\",
)


@callback(
    Output(\"carrier-bar\", \"figure\"),
    Output(\"routes-bar\", \"figure\"),
    Output(\"heat-hw\", \"figure\"),
    Output(\"flights-notes\", \"children\"),
    Input(\"topn\", \"value\"),
)
def update_flights(topn):
    try:
        cdf = carrier_delay_df().to_pandas()
        fig1 = px.bar(
            cdf, x=\"AIRLINE_NAME\", y=\"avg_dep_delay\",
            title=\"Average Departure Delay by Airline (minutes)\",
            labels={\"AIRLINE_NAME\": \"Airline\", \"avg_dep_delay\": \"Avg delay (min)\"},
        )
        fig1.update_layout(xaxis_tickangle=30)

        rdf = route_volume_df(int(topn)).to_pandas()
        fig2 = px.bar(
            rdf, x=\"ROUTE\", y=\"flights\",
            title=f\"Top {int(topn)} Routes by Number of Flights\",
            labels={\"ROUTE\": \"Route\", \"flights\": \"Flights\"},
        )
        fig2.update_layout(xaxis_tickangle=45)

        hdf = hour_weekday_df().to_pandas()
        weekday_names = {1: \"Mon\", 2: \"Tue\", 3: \"Wed\", 4: \"Thu\", 5: \"Fri\", 6: \"Sat\", 7: \"Sun\"}
        hdf[\"WEEKDAY\"] = hdf[\"WEEKDAY\"].map(weekday_names)
        fig3 = px.density_heatmap(
            hdf, x=\"HOUR\", y=\"WEEKDAY\", z=\"flights\",
            nbinsx=24,
            title=\"Flights by Hour × Weekday\",
            labels={\"HOUR\": \"Hour (24h)\", \"WEEKDAY\": \"Weekday\", \"flights\": \"Flights\"},
        )

        worst = cdf.loc[cdf[\"avg_dep_delay\"].idxmax()]
        best = cdf.loc[cdf[\"avg_dep_delay\"].idxmin()]
        note = html.Ul(
            [
                html.Li(f\"Highest average departure delay: {worst['AIRLINE_NAME']} ({worst['avg_dep_delay']:.1f} min).\"),
                html.Li(f\"Lowest average departure delay: {best['AIRLINE_NAME']} ({best['avg_dep_delay']:.1f} min).\"),
                html.Li(\"Busiest routes are concentrated among a few hub pairs.\"),
                html.Li(\"Flight volume peaks around commute hours on weekdays.\"),
            ]
        )

        return fig1, fig2, fig3, note

    except Exception as e:
        msg = html.Pre(f\"Error while building charts: {e}\")
        return no_update, no_update, no_update, msg
