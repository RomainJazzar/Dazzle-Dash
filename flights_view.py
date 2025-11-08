# flights_view.py - Fully wired filtering callbacks
from pathlib import Path
import polars as pl
import plotly.express as px
import plotly.graph_objects as go
import dash_bootstrap_components as dbc
from dash import html, dcc, dash_table, callback, Input, Output, State, no_update

px.defaults.template = "plotly_dark"

ROOT = Path(__file__).parent
DATA = ROOT / "data"

FLIGHTS_CSV  = DATA / "flights.csv"
AIRLINES_CSV = DATA / "airlines.csv"
AIRPORTS_CSV = DATA / "airports.csv"

_airlines_cache = None
_airports_cache = None
_flights_cache = None

def _load():
    global _airlines_cache, _airports_cache, _flights_cache
    missing = [p.name for p in (FLIGHTS_CSV, AIRLINES_CSV, AIRPORTS_CSV) if not p.exists()]
    if missing:
        msg = f"Missing files in ./data: {', '.join(missing)}"
        return None, None, None, msg

    flights = pl.read_csv(FLIGHTS_CSV, infer_schema_length=20000, ignore_errors=True)
    airlines = pl.read_csv(AIRLINES_CSV).rename({"IATA_CODE": "AIRLINE", "AIRLINE": "AIRLINE_NAME"})
    airports = pl.read_csv(AIRPORTS_CSV)

    if "SCHEDULED_DEPARTURE" not in flights.columns and "CRS_DEP_TIME" in flights.columns:
        flights = flights.rename({"CRS_DEP_TIME": "SCHEDULED_DEPARTURE"})

    _airlines_cache = airlines
    _airports_cache = airports
    _flights_cache = flights
    return flights, airlines, airports, None

def _filter_data(flights, airlines_list, origin_airport, hour_range, include_cancelled):
    """Apply filters to flights dataframe. Returns Polars DF."""
    filtered = flights.clone()
    
    # Add hour column for filtering
    filtered = filtered.with_columns(
        (pl.col("SCHEDULED_DEPARTURE").cast(pl.Int64, strict=False) // 100).alias("hour")
    )
    
    if airlines_list and len(airlines_list) > 0:
        filtered = filtered.filter(pl.col("AIRLINE").is_in(airlines_list))
    
    if origin_airport:
        filtered = filtered.filter(pl.col("ORIGIN_AIRPORT") == origin_airport)
    
    if hour_range and len(hour_range) == 2:
        filtered = filtered.filter(
            (pl.col("hour") >= hour_range[0]) & (pl.col("hour") <= hour_range[1])
        )
    
    if not include_cancelled or (isinstance(include_cancelled, list) and len(include_cancelled) == 0):
        filtered = filtered.filter(pl.col("CANCELLED") == 0)
    
    return filtered

def _kpi_card(title, value, sub=None):
    return html.Div(className="kpi", children=[
        html.Div(className="kpi-title", children=title),
        html.Div(className="kpi-value", children=value),
        html.Div(className="kpi-sub", children=sub or "")
    ])

def _insight(text):
    return html.P(text, className="card-insight")

def build_layout():
    flights, airlines, airports, err = _load()
    if err:
        return html.Div(className="wrap", children=[
            html.H1("Flights Dataset"),
            html.Div(className="card", children=[
                html.H2("Data Error"),
                html.P(err),
                html.P("Place airlines.csv, airports.csv, flights.csv in ./data then refresh.")
            ])
        ])

    airline_options = sorted(airlines["AIRLINE"].unique().to_list())
    airport_options = sorted(airports["IATA_CODE"].unique().to_list())

    # ========== FILTER ROW ==========
    filter_row = html.Div(
        className="filter-row",
        children=[
            dbc.Row([
                dbc.Col([
                    html.Label("Airlines:", style={"fontWeight": "600", "fontSize": "0.9rem"}),
                    dcc.Dropdown(
                        id="ddl-airlines",
                        options=[{"label": code, "value": code} for code in airline_options],
                        value=[],
                        multi=True,
                        placeholder="All airlines"
                    )
                ], md=3),
                dbc.Col([
                    html.Label("Origin Airport:", style={"fontWeight": "600", "fontSize": "0.9rem"}),
                    dcc.Dropdown(
                        id="ddl-origin",
                        options=[{"label": code, "value": code} for code in airport_options],
                        value=None,
                        placeholder="Any origin"
                    )
                ], md=3),
                dbc.Col([
                    html.Label("Hour of Day:", style={"fontWeight": "600", "fontSize": "0.9rem"}),
                    dcc.RangeSlider(
                        id="rng-hour",
                        min=0, max=23, value=[0, 23],
                        marks={0: "0", 6: "6", 12: "12", 18: "18", 23: "23"},
                        tooltip={"placement": "bottom"}
                    )
                ], md=3),
                dbc.Col([
                    html.Label("", style={"height": "24px"}),
                    dbc.Checklist(
                        id="chk-cancelled",
                        options=[{"label": " Include cancelled", "value": "inc"}],
                        value=[]
                    )
                ], md=2),
                dbc.Col([
                    html.Label("", style={"height": "24px"}),
                    dbc.Button("Reset", id="btn-reset", color="secondary", outline=True, size="sm")
                ], md=1)
            ], className="align-items-end", style={"gap": "8px"})
        ],
        style={
            "backgroundColor": "#0f172a",
            "border": "1px solid #1f2937",
            "borderRadius": "8px",
            "padding": "16px",
            "marginTop": "16px",
            "marginBottom": "24px"
        }
    )

    # ========== INITIAL KPI ROW (will update via callback) ==========
    kpi_row = html.Div(id="kpi-container", className="kpi-row", children=[])

    # ========== TAB 1: AIRLINE PERFORMANCE ==========
    tab1_content = dbc.Tab(
        label="Airline Performance",
        children=[
            html.P("airlines.csv + flights.csv", className="source-badge"),
            html.P("Which airlines perform best and worst?"),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-airline-bar")]),
            _insight("Airlines show wide variation in delays."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-airline-box")]),
            _insight("Boxplots reveal outliers and consistency patterns."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-airline-ontime")]),
            _insight("On-time vs delayed split shows reliability."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-airline-bubble")]),
            _insight("Bubble size reflects flight volume; position shows delay & cancel rate."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-airline-pareto")]),
            _insight("Pareto reveals that a few airlines contribute most delays."),
        ]
    )

    # ========== TAB 2: ROUTES & AIRPORTS ==========
    tab2_content = dbc.Tab(
        label="Routes & Airports",
        children=[
            html.P("airports.csv + flights.csv", className="source-badge"),
            html.P("Where do most flights go?"),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-routes")]),
            _insight("High-traffic corridors dominate the network."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-airports")]),
            _insight("Throughput is concentrated at major hubs."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-routes-delay")]),
            _insight("Some routes have chronic delays due to congestion or distance."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-routes-cancel")]),
            _insight("Weather and operational issues drive route cancellations."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-airport-scatter")]),
            _insight("Larger hubs often have higher delays but vary by region."),
        ]
    )

    # ========== TAB 3: TIME PATTERNS ==========
    tab3_content = dbc.Tab(
        label="Time Patterns",
        children=[
            html.P("flights.csv", className="source-badge"),
            html.P("When do delays peak?"),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-dow")]),
            _insight("Day-of-week patterns are subtle."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-heat")]),
            _insight("Volume peaks during business hours."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-month-line")]),
            _insight("Seasonal patterns emerge; summer/winter often worse."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-hour-box")]),
            _insight("Early morning flights are most reliable; evening sees more delays."),
        ]
    )

    # ========== TAB 4: DELAY DISTRIBUTION ==========
    tab4_content = dbc.Tab(
        label="Delay Distribution",
        children=[
            html.P("flights.csv", className="source-badge"),
            html.P("How are delays distributed?"),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-hist")]),
            _insight("Distribution right-skewed; most flights on-time or slightly early."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-delay-cdf")]),
            _insight("CDF shows percentiles; P90/P95 highlight worst-case scenarios."),
            html.Div(className="card col-12", children=[dcc.Graph(id="g-delay-violin")]),
            _insight("Violin plots reveal distribution shape varies by weekday."),
        ]
    )

    # ========== TAB 5: DATA PREVIEWS ==========
    airlines_preview = airlines.head(100).to_pandas().to_dict("records")
    airports_preview = airports.head(100).to_pandas().to_dict("records")
    flights_preview = _flights_cache.head(100).to_pandas().to_dict("records") if _flights_cache is not None else []

    tab5_content = dbc.Tab(
        label="Data Previews",
        children=[
            html.P("airlines.csv + airports.csv + flights.csv", className="source-badge"),
            html.H3("Data Previews & Schemas"),
            html.P("Expand to view sample data and schema details."),
            dbc.Accordion([
                dbc.AccordionItem(
                    title="Airlines",
                    children=[
                        html.P(f"airlines.csv: {airlines.height} rows × {len(airlines.columns)} cols", 
                               style={"fontSize": "0.85rem", "color": "#9ca3af", "marginBottom": "8px"}),
                        html.Button("Download preview CSV", id="btn-dl-airlines", n_clicks=0,
                                    style={"fontSize": "12px", "padding": "4px 12px", "marginBottom": "12px"}),
                        dcc.Download(id="dl-airlines"),
                        dash_table.DataTable(
                            id="tbl-airlines",
                            data=airlines_preview,
                            columns=[{"name": c, "id": c} for c in airlines_preview[0].keys()] if airlines_preview else [],
                            page_size=15,
                            style_table={"maxHeight": "420px", "overflowY": "auto"},
                            style_cell={"fontSize": "14px", "padding": "6px"}
                        )
                    ]
                ),
                dbc.AccordionItem(
                    title="Airports",
                    children=[
                        html.P(f"airports.csv: {airports.height} rows × {len(airports.columns)} cols",
                               style={"fontSize": "0.85rem", "color": "#9ca3af", "marginBottom": "8px"}),
                        html.Button("Download preview CSV", id="btn-dl-airports", n_clicks=0,
                                    style={"fontSize": "12px", "padding": "4px 12px", "marginBottom": "12px"}),
                        dcc.Download(id="dl-airports"),
                        dash_table.DataTable(
                            id="tbl-airports",
                            data=airports_preview,
                            columns=[{"name": c, "id": c} for c in airports_preview[0].keys()] if airports_preview else [],
                            page_size=15,
                            style_table={"maxHeight": "420px", "overflowY": "auto"},
                            style_cell={"fontSize": "14px", "padding": "6px"}
                        )
                    ]
                ),
                dbc.AccordionItem(
                    title="Flights (sample)",
                    children=[
                        html.P(f"flights.csv: {_flights_cache.height:,} rows total (showing first 100)",
                               style={"fontSize": "0.85rem", "color": "#9ca3af", "marginBottom": "8px"}),
                        html.Button("Download preview CSV", id="btn-dl-flights", n_clicks=0,
                                    style={"fontSize": "12px", "padding": "4px 12px", "marginBottom": "12px"}),
                        dcc.Download(id="dl-flights"),
                        dash_table.DataTable(
                            id="tbl-flights",
                            data=flights_preview,
                            columns=[{"name": c, "id": c} for c in flights_preview[0].keys()] if flights_preview else [],
                            page_size=10,
                            style_table={"maxHeight": "420px", "overflowX": "auto", "overflowY": "auto"},
                            style_cell={"fontSize": "12px", "padding": "4px"}
                        )
                    ]
                )
            ])
        ]
    )

    # ========== ASSEMBLE PAGE ==========
    return html.Div(className="wrap", children=[
        html.H1("Flights Dataset"),
        html.P("2015 U.S. flight delays: explore by airline, route, time, and distribution."),
        
        filter_row,
        kpi_row,

        dbc.Tabs([
            tab1_content,
            tab2_content,
            tab3_content,
            tab4_content,
            tab5_content,
        ], class_name="mb-4"),
    ])


# ========== CALLBACKS ==========

def register_callbacks(app):
    """Register all filtering callbacks."""

    @app.callback(
        Output("kpi-container", "children"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_kpis(airlines_list, origin, hour_range, include_cancelled):
        """Update KPI cards based on filters."""
        flights = _flights_cache
        if flights is None:
            return no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        total = int(filtered.height)
        avg_dep = filtered.select(pl.col("DEPARTURE_DELAY").mean()).item() or 0
        avg_arr = filtered.select(pl.col("ARRIVAL_DELAY").mean()).item() or 0
        cancel_rate = 100 * (filtered.select(pl.col("CANCELLED").mean()).item() or 0)
        
        return [
            _kpi_card("Total Flights", f"{total:,}", "filtered"),
            _kpi_card("Avg Dep Delay", f"{avg_dep:.1f} min", "minutes"),
            _kpi_card("Avg Arr Delay", f"{avg_arr:.1f} min", "minutes"),
            _kpi_card("Cancellation Rate", f"{cancel_rate:.1f}%", "percentage")
        ]

    @app.callback(
        Output("g-airline-bar", "figure"),
        Output("g-airline-box", "figure"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_airline_tab(airlines_list, origin, hour_range, include_cancelled):
        """Update Airline Performance charts."""
        flights = _flights_cache
        if flights is None:
            return no_update, no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        # Bar: avg departure delay by airline
        by_airline = (
            filtered
            .group_by("AIRLINE")
            .agg(pl.col("DEPARTURE_DELAY").mean().alias("avg_dep_delay"))
            .join(_airlines_cache, on="AIRLINE", how="left")
            .sort("avg_dep_delay", descending=True)
            .with_columns(pl.col("avg_dep_delay").round(1))
        )
        fig_bar = px.bar(
            by_airline.to_pandas(),
            x="AIRLINE_NAME", y="avg_dep_delay",
            title="Avg Departure Delay by Airline",
            labels={"AIRLINE_NAME": "Airline", "avg_dep_delay": "Delay (min)"},
            height=350
        )
        fig_bar.update_layout(xaxis_tickangle=-45, margin={"b": 100})
        
        # Box: arrival delay distribution (sampled)
        sample_n = min(60_000, filtered.height)
        sample = filtered.sample(n=sample_n, shuffle=True, seed=42).join(_airlines_cache, on="AIRLINE", how="left")
        fig_box = px.box(
            sample.to_pandas(),
            x="AIRLINE_NAME", y="ARRIVAL_DELAY",
            title=f"Arrival Delay Distribution (sample {sample_n:,})",
            labels={"AIRLINE_NAME": "Airline", "ARRIVAL_DELAY": "Delay (min)"},
            height=350
        )
        fig_box.update_layout(xaxis_tickangle=-45, margin={"b": 100})
        
        return fig_bar, fig_box

    @app.callback(
        Output("g-airline-ontime", "figure"),
        Output("g-airline-bubble", "figure"),
        Output("g-airline-pareto", "figure"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_airline_tab_extra(airlines_list, origin, hour_range, include_cancelled):
        """Update extra Airline Performance charts."""
        flights = _flights_cache
        if flights is None:
            return no_update, no_update, no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        if filtered.height == 0:
            empty = dcc.Markdown("No data for current filters.")
            return empty, empty, empty
        
        # 1) On-time stacked bar
        ontime_data = (
            filtered
            .filter(pl.col("CANCELLED") == 0)
            .with_columns((pl.col("ARRIVAL_DELAY") <= 0).cast(pl.Int32).alias("ontime"))
            .group_by("AIRLINE")
            .agg([
                pl.col("ontime").sum().alias("on_time"),
                (pl.len() - pl.col("ontime").sum()).alias("delayed")
            ])
            .join(_airlines_cache, on="AIRLINE", how="left")
            .with_columns([
                (pl.col("on_time") / (pl.col("on_time") + pl.col("delayed")) * 100).alias("ontime_pct"),
                (pl.col("delayed") / (pl.col("on_time") + pl.col("delayed")) * 100).alias("delayed_pct")
            ])
            .sort("ontime_pct", descending=True)
        )
        
        if ontime_data.height > 0:
            df_ontime = ontime_data.to_pandas()
            fig_ontime = go.Figure()
            fig_ontime.add_trace(go.Bar(
                x=df_ontime["AIRLINE_NAME"], y=df_ontime["ontime_pct"],
                name="On-time", marker_color="#22d3ee"
            ))
            fig_ontime.add_trace(go.Bar(
                x=df_ontime["AIRLINE_NAME"], y=df_ontime["delayed_pct"],
                name="Delayed", marker_color="#ef4444"
            ))
            fig_ontime.update_layout(
                barmode="stack",
                title="On-time vs Delayed by Airline (%)",
                xaxis_title="Airline",
                yaxis_title="Percentage",
                xaxis_tickangle=-45,
                height=350,
                margin={"b": 100}
            )
        else:
            fig_ontime = dcc.Markdown("No data for current filters.")
        
        # 2) Bubble scatter
        bubble_data = (
            filtered
            .group_by("AIRLINE")
            .agg([
                pl.col("ARRIVAL_DELAY").mean().alias("avg_delay"),
                (pl.col("CANCELLED").mean() * 100).alias("cancel_rate"),
                pl.len().alias("flights")
            ])
            .join(_airlines_cache, on="AIRLINE", how="left")
        )
        
        if bubble_data.height > 0:
            df_bubble = bubble_data.to_pandas()
            fig_bubble = px.scatter(
                df_bubble,
                x="avg_delay", y="cancel_rate", size="flights",
                text="AIRLINE_NAME",
                title="Airline Bubble: Delay vs Cancel Rate",
                labels={"avg_delay": "Avg Arrival Delay (min)", "cancel_rate": "Cancel Rate (%)", "flights": "Flights"},
                height=400
            )
            fig_bubble.update_traces(textposition="top center")
        else:
            fig_bubble = dcc.Markdown("No data for current filters.")
        
        # 3) Pareto
        pareto_data = (
            filtered
            .filter(pl.col("ARRIVAL_DELAY") > 0)
            .group_by("AIRLINE")
            .agg(pl.len().alias("delayed_flights"))
            .join(_airlines_cache, on="AIRLINE", how="left")
            .sort("delayed_flights", descending=True)
        )
        
        if pareto_data.height > 0:
            df_pareto = pareto_data.to_pandas()
            df_pareto["cum_pct"] = 100 * df_pareto["delayed_flights"].cumsum() / df_pareto["delayed_flights"].sum()
            
            fig_pareto = go.Figure()
            fig_pareto.add_trace(go.Bar(
                x=df_pareto["AIRLINE_NAME"], y=df_pareto["delayed_flights"],
                name="Delayed Flights", marker_color="#a78bfa"
            ))
            fig_pareto.add_trace(go.Scatter(
                x=df_pareto["AIRLINE_NAME"], y=df_pareto["cum_pct"],
                name="Cumulative %", mode="lines+markers",
                yaxis="y2", marker_color="#22d3ee", line_color="#22d3ee"
            ))
            fig_pareto.update_layout(
                title="Pareto: Delayed Flights by Airline",
                xaxis_title="Airline",
                yaxis_title="Delayed Flights",
                yaxis2=dict(title="Cumulative %", overlaying="y", side="right", range=[0, 100]),
                xaxis_tickangle=-45,
                height=350,
                margin={"b": 100}
            )
        else:
            fig_pareto = dcc.Markdown("No data for current filters.")
        
        return fig_ontime, fig_bubble, fig_pareto

    @app.callback(
        Output("g-routes", "figure"),
        Output("g-airports", "figure"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_routes_tab(airlines_list, origin, hour_range, include_cancelled):
        """Update Routes & Airports charts."""
        flights = _flights_cache
        if flights is None:
            return no_update, no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        # Routes: top 20
        routes = (
            filtered.group_by(["ORIGIN_AIRPORT", "DESTINATION_AIRPORT"])
            .agg(pl.len().alias("flights"))
            .sort("flights", descending=True)
            .head(20)
        )
        a1 = _airports_cache.rename({"IATA_CODE": "ORIGIN_AIRPORT", "CITY": "ORIGIN_CITY"})
        a2 = _airports_cache.rename({"IATA_CODE": "DESTINATION_AIRPORT", "CITY": "DEST_CITY"})
        routes = (routes
            .join(a1.select(["ORIGIN_AIRPORT", "ORIGIN_CITY"]), on="ORIGIN_AIRPORT", how="left")
            .join(a2.select(["DESTINATION_AIRPORT", "DEST_CITY"]), on="DESTINATION_AIRPORT", how="left")
            .with_columns((pl.col("ORIGIN_CITY") + " → " + pl.col("DEST_CITY")).alias("route"))
        )
        fig_routes = px.bar(
            routes.to_pandas(),
            x="route", y="flights",
            title="Top 20 Routes",
            labels={"route": "Route", "flights": "Count"},
            height=350
        )
        fig_routes.update_layout(xaxis_tickangle=-45, margin={"b": 100})
        
        # Airports: throughput
        origin_ct = filtered.group_by("ORIGIN_AIRPORT").agg(pl.len().alias("out"))
        dest_ct = filtered.group_by("DESTINATION_AIRPORT").agg(pl.len().alias("in"))
        through = (
            origin_ct.join(dest_ct, left_on="ORIGIN_AIRPORT", right_on="DESTINATION_AIRPORT", how="outer")
            .with_columns([
                pl.coalesce([pl.col("ORIGIN_AIRPORT"), pl.col("DESTINATION_AIRPORT")]).alias("IATA_CODE"),
                (pl.coalesce([pl.col("out"), pl.lit(0)]) + pl.coalesce([pl.col("in"), pl.lit(0)])).alias("throughput")
            ])
            .select(["IATA_CODE", "throughput"])
            .join(_airports_cache.select(["IATA_CODE", "CITY"]), on="IATA_CODE", how="left")
            .with_columns((pl.col("IATA_CODE") + " (" + pl.col("CITY") + ")").alias("label"))
            .sort("throughput", descending=True)
            .head(20)
        )
        fig_airports = px.bar(
            through.to_pandas(),
            x="label", y="throughput",
            title="Top 20 Airports by Throughput",
            labels={"label": "Airport", "throughput": "Count"},
            height=350
        )
        fig_airports.update_layout(xaxis_tickangle=-45, margin={"b": 100})
        
        return fig_routes, fig_airports

    @app.callback(
        Output("g-routes-delay", "figure"),
        Output("g-routes-cancel", "figure"),
        Output("g-airport-scatter", "figure"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_routes_tab_extra(airlines_list, origin, hour_range, include_cancelled):
        """Update extra Routes & Airports charts."""
        flights = _flights_cache
        if flights is None:
            return no_update, no_update, no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        if filtered.height == 0:
            empty = dcc.Markdown("No data for current filters.")
            return empty, empty, empty
        
        # 1) Routes by delay
        routes_delay = (
            filtered
            .group_by(["ORIGIN_AIRPORT", "DESTINATION_AIRPORT"])
            .agg([
                pl.col("ARRIVAL_DELAY").mean().alias("avg_delay"),
                pl.len().alias("flights")
            ])
            .filter(pl.col("flights") >= 100)
            .sort("avg_delay", descending=True)
            .head(20)
        )
        a1 = _airports_cache.rename({"IATA_CODE": "ORIGIN_AIRPORT", "CITY": "ORIGIN_CITY"})
        a2 = _airports_cache.rename({"IATA_CODE": "DESTINATION_AIRPORT", "CITY": "DEST_CITY"})
        routes_delay = (routes_delay
            .join(a1.select(["ORIGIN_AIRPORT", "ORIGIN_CITY"]), on="ORIGIN_AIRPORT", how="left")
            .join(a2.select(["DESTINATION_AIRPORT", "DEST_CITY"]), on="DESTINATION_AIRPORT", how="left")
            .with_columns((pl.col("ORIGIN_CITY") + " → " + pl.col("DEST_CITY")).alias("route"))
        )
        
        if routes_delay.height > 0:
            fig_routes_delay = px.bar(
                routes_delay.to_pandas(),
                x="route", y="avg_delay",
                title="Top 20 Routes by Avg Arrival Delay",
                labels={"route": "Route", "avg_delay": "Avg Delay (min)"},
                height=350
            )
            fig_routes_delay.update_layout(xaxis_tickangle=-45, margin={"b": 100})
        else:
            fig_routes_delay = dcc.Markdown("No data for current filters.")
        
        # 2) Routes by cancel rate
        routes_cancel = (
            filtered
            .group_by(["ORIGIN_AIRPORT", "DESTINATION_AIRPORT"])
            .agg([
                (pl.col("CANCELLED").mean() * 100).alias("cancel_rate"),
                pl.len().alias("flights")
            ])
            .filter(pl.col("flights") >= 100)
            .sort("cancel_rate", descending=True)
            .head(20)
        )
        routes_cancel = (routes_cancel
            .join(a1.select(["ORIGIN_AIRPORT", "ORIGIN_CITY"]), on="ORIGIN_AIRPORT", how="left")
            .join(a2.select(["DESTINATION_AIRPORT", "DEST_CITY"]), on="DESTINATION_AIRPORT", how="left")
            .with_columns((pl.col("ORIGIN_CITY") + " → " + pl.col("DEST_CITY")).alias("route"))
        )
        
        if routes_cancel.height > 0:
            fig_routes_cancel = px.bar(
                routes_cancel.to_pandas(),
                x="route", y="cancel_rate",
                title="Top 20 Routes by Cancel Rate (%)",
                labels={"route": "Route", "cancel_rate": "Cancel Rate (%)"},
                height=350
            )
            fig_routes_cancel.update_layout(xaxis_tickangle=-45, margin={"b": 100})
        else:
            fig_routes_cancel = dcc.Markdown("No data for current filters.")
        
        # 3) Airport scatter
        origin_ct = filtered.group_by("ORIGIN_AIRPORT").agg([
            pl.len().alias("out"),
            pl.col("ARRIVAL_DELAY").mean().alias("avg_delay_out")
        ])
        dest_ct = filtered.group_by("DESTINATION_AIRPORT").agg([
            pl.len().alias("in"),
            pl.col("ARRIVAL_DELAY").mean().alias("avg_delay_in")
        ])
        
        airport_scatter = (
            origin_ct.join(dest_ct, left_on="ORIGIN_AIRPORT", right_on="DESTINATION_AIRPORT", how="outer")
            .with_columns([
                pl.coalesce([pl.col("ORIGIN_AIRPORT"), pl.col("DESTINATION_AIRPORT")]).alias("IATA_CODE"),
                (pl.coalesce([pl.col("out"), pl.lit(0)]) + pl.coalesce([pl.col("in"), pl.lit(0)])).alias("throughput"),
                ((pl.coalesce([pl.col("avg_delay_out"), pl.lit(0)]) * pl.coalesce([pl.col("out"), pl.lit(1)]) +
                  pl.coalesce([pl.col("avg_delay_in"), pl.lit(0)]) * pl.coalesce([pl.col("in"), pl.lit(1)])) /
                 (pl.coalesce([pl.col("out"), pl.lit(0)]) + pl.coalesce([pl.col("in"), pl.lit(0)]) + 1)).alias("avg_delay")
            ])
            .select(["IATA_CODE", "throughput", "avg_delay"])
            .join(_airports_cache.select(["IATA_CODE", "CITY", "STATE", "AIRPORT"]), on="IATA_CODE", how="left")
            .filter(pl.col("throughput") >= 100)
        )
        
        if airport_scatter.height > 0:
            df_scatter = airport_scatter.to_pandas()
            fig_airport_scatter = px.scatter(
                df_scatter,
                x="throughput", y="avg_delay",
                size="throughput", color="STATE",
                hover_data=["IATA_CODE", "CITY", "AIRPORT"],
                title="Airport Scatter: Throughput vs Delay",
                labels={"throughput": "Throughput", "avg_delay": "Avg Delay (min)", "STATE": "State"},
                height=450
            )
        else:
            fig_airport_scatter = dcc.Markdown("No data for current filters.")
        
        return fig_routes_delay, fig_routes_cancel, fig_airport_scatter

    @app.callback(
        Output("g-dow", "figure"),
        Output("g-heat", "figure"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_time_tab(airlines_list, origin, hour_range, include_cancelled):
        """Update Time Patterns charts."""
        flights = _flights_cache
        if flights is None:
            return no_update, no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        # DOW line
        by_dow = (
            filtered
            .with_columns(pl.col("DAY_OF_WEEK").cast(pl.Int8, strict=False).alias("dow"))
            .group_by("dow").agg(pl.col("ARRIVAL_DELAY").mean().alias("avg_arr_delay"))
            .sort("dow")
        )
        fig_dow = px.line(
            by_dow.to_pandas(),
            x="dow", y="avg_arr_delay",
            markers=True,
            title="Avg Arrival Delay by Day of Week",
            labels={"dow": "Day (1=Mon)", "avg_arr_delay": "Delay (min)"},
            height=350
        )
        
        # Heatmap: hour x DOW
        heat = (
            filtered
            .with_columns([
                (pl.col("hour")).alias("hour"),  # hour already computed in _filter_data
                pl.col("DAY_OF_WEEK").cast(pl.Int8, strict=False).alias("dow")
            ])
            .group_by(["hour", "dow"]).agg(pl.len().alias("n"))
            .pivot(values="n", index="hour", columns="dow")
            .sort("hour")
            .fill_null(0)
        )
        matrix = heat.drop("hour").to_pandas().to_numpy(dtype=float) if heat.height > 0 else []
        hours = heat["hour"].to_list() if heat.height > 0 else []
        dows = [1, 2, 3, 4, 5, 6, 7]
        
        if len(matrix) > 0:
            fig_heat = px.imshow(
                matrix,
                x=[f"D{d}" for d in dows], y=[f"{int(h):02d}:00" for h in hours],
                title="Flight Volume by Hour × Day of Week",
                labels={"color": "Flights"},
                height=500
            )
        else:
            fig_heat = go.Figure()
            fig_heat.add_annotation(text="No data for current filters")
            fig_heat.update_layout(height=350, title="Flight Volume by Hour × Day of Week")
        
        return fig_dow, fig_heat

    @app.callback(
        Output("g-month-line", "figure"),
        Output("g-hour-box", "figure"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_time_tab_extra(airlines_list, origin, hour_range, include_cancelled):
        """Update extra Time Patterns charts."""
        flights = _flights_cache
        if flights is None:
            return no_update, no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        if filtered.height == 0:
            empty = dcc.Markdown("No data for current filters.")
            return empty, empty
        
        # 1) Monthly line
        by_month = (
            filtered
            .with_columns(pl.col("MONTH").cast(pl.Int8, strict=False).alias("month"))
            .group_by("month")
            .agg(pl.col("ARRIVAL_DELAY").mean().alias("avg_arr_delay"))
            .sort("month")
        )
        
        if by_month.height > 0:
            fig_month = px.line(
                by_month.to_pandas(),
                x="month", y="avg_arr_delay",
                markers=True,
                title="Avg Arrival Delay by Month",
                labels={"month": "Month", "avg_arr_delay": "Delay (min)"},
                height=350
            )
            fig_month.update_xaxes(tickmode="linear", tick0=1, dtick=1)
        else:
            fig_month = dcc.Markdown("No data for current filters.")
        
        # 2) Hour box
        sample_n = min(100_000, filtered.height)
        sample = filtered.sample(n=sample_n, shuffle=True, seed=42)
        
        if sample.height > 0:
            df_box = sample.to_pandas()
            fig_hour_box = px.box(
                df_box,
                x="hour", y="ARRIVAL_DELAY",
                title=f"Arrival Delay by Hour (sample {sample_n:,})",
                labels={"hour": "Hour of Day", "ARRIVAL_DELAY": "Delay (min)"},
                height=400
            )
            fig_hour_box.update_xaxes(tickmode="linear", tick0=0, dtick=2)
        else:
            fig_hour_box = dcc.Markdown("No data for current filters.")
        
        return fig_month, fig_hour_box

    @app.callback(
        Output("g-hist", "figure"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_delay_tab(airlines_list, origin, hour_range, include_cancelled):
        """Update Delay Distribution histogram."""
        flights = _flights_cache
        if flights is None:
            return no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        # Histogram: trimmed arrival delay
        hist = (
            filtered
            .select(pl.col("ARRIVAL_DELAY").alias("delay"))
            .filter(pl.col("delay").is_not_null())
            .filter((pl.col("delay") >= -60) & (pl.col("delay") <= 180))
        )
        
        if hist.height > 0:
            fig_hist = px.histogram(
                hist.to_pandas(), x="delay", nbins=60,
                title="Arrival Delay Distribution (trimmed -60..180 min)",
                labels={"delay": "Delay (min)", "count": "Frequency"},
                height=350
            )
        else:
            fig_hist = go.Figure()
            fig_hist.add_annotation(text="No data for current filters")
            fig_hist.update_layout(height=350, title="Arrival Delay Distribution")
        
        return fig_hist

    @app.callback(
        Output("g-delay-cdf", "figure"),
        Output("g-delay-violin", "figure"),
        Input("ddl-airlines", "value"),
        Input("ddl-origin", "value"),
        Input("rng-hour", "value"),
        Input("chk-cancelled", "value"),
    )
    def update_delay_tab_extra(airlines_list, origin, hour_range, include_cancelled):
        """Update extra Delay Distribution charts."""
        flights = _flights_cache
        if flights is None:
            return no_update, no_update
        
        filtered = _filter_data(flights, airlines_list, origin, hour_range, include_cancelled)
        
        if filtered.height == 0:
            empty = dcc.Markdown("No data for current filters.")
            return empty, empty
        
        # 1) CDF
        cdf_data = (
            filtered
            .select(pl.col("ARRIVAL_DELAY").alias("delay"))
            .filter(pl.col("delay").is_not_null())
            .filter((pl.col("delay") >= -60) & (pl.col("delay") <= 180))
            .sort("delay")
        )
        
        if cdf_data.height > 0:
            df_cdf = cdf_data.to_pandas()
            df_cdf["cdf"] = (df_cdf.index + 1) / len(df_cdf)
            
            # Compute percentiles
            p50 = df_cdf["delay"].quantile(0.50)
            p90 = df_cdf["delay"].quantile(0.90)
            p95 = df_cdf["delay"].quantile(0.95)
            
            fig_cdf = go.Figure()
            fig_cdf.add_trace(go.Scatter(
                x=df_cdf["delay"], y=df_cdf["cdf"],
                mode="lines", name="CDF", line_color="#22d3ee"
            ))
            fig_cdf.add_vline(x=p50, line_dash="dash", line_color="#a78bfa", 
                             annotation_text=f"P50: {p50:.1f}", annotation_position="top left")
            fig_cdf.add_vline(x=p90, line_dash="dash", line_color="#ef4444",
                             annotation_text=f"P90: {p90:.1f}", annotation_position="top left")
            fig_cdf.add_vline(x=p95, line_dash="dash", line_color="#f97316",
                             annotation_text=f"P95: {p95:.1f}", annotation_position="top left")
            fig_cdf.update_layout(
                title="Empirical CDF of Arrival Delay",
                xaxis_title="Delay (min)",
                yaxis_title="Cumulative Probability",
                height=400
            )
        else:
            fig_cdf = dcc.Markdown("No data for current filters.")
        
        # 2) Violin by weekday
        sample_n = min(100_000, filtered.height)
        sample = (
            filtered
            .filter(pl.col("CANCELLED") == 0)
            .filter(pl.col("ARRIVAL_DELAY").is_not_null())
            .filter((pl.col("ARRIVAL_DELAY") >= -60) & (pl.col("ARRIVAL_DELAY") <= 180))
            .with_columns(pl.col("DAY_OF_WEEK").cast(pl.Int8, strict=False).alias("dow"))
            .sample(n=min(sample_n, filtered.height), shuffle=True, seed=42)
        )
        
        if sample.height > 0:
            df_violin = sample.to_pandas()
            fig_violin = px.violin(
                df_violin,
                x="dow", y="ARRIVAL_DELAY",
                title=f"Arrival Delay by Weekday (sample {sample.height:,})",
                labels={"dow": "Day of Week (1=Mon)", "ARRIVAL_DELAY": "Delay (min)"},
                height=400
            )
        else:
            fig_violin = dcc.Markdown("No data for current filters.")
        
        return fig_cdf, fig_violin

    @app.callback(
        Output("ddl-airlines", "value"),
        Output("ddl-origin", "value"),
        Output("rng-hour", "value"),
        Output("chk-cancelled", "value"),
        Input("btn-reset", "n_clicks"),
        prevent_initial_call=True
    )
    def reset_filters(n_clicks):
        """Reset all filters to defaults."""
        return [], None, [0, 23], []

    @app.callback(
        Output("dl-airlines", "data"),
        Input("btn-dl-airlines", "n_clicks"),
        prevent_initial_call=True
    )
    def download_airlines(n):
        """Download airlines preview CSV."""
        if _airlines_cache is None:
            return no_update
        df = _airlines_cache.head(100).to_pandas()
        return dcc.send_data_frame(df.to_csv, "airlines_preview.csv", index=False)

    @app.callback(
        Output("dl-airports", "data"),
        Input("btn-dl-airports", "n_clicks"),
        prevent_initial_call=True
    )
    def download_airports(n):
        """Download airports preview CSV."""
        if _airports_cache is None:
            return no_update
        df = _airports_cache.head(100).to_pandas()
        return dcc.send_data_frame(df.to_csv, "airports_preview.csv", index=False)

    @app.callback(
        Output("dl-flights", "data"),
        Input("btn-dl-flights", "n_clicks"),
        prevent_initial_call=True
    )
    def download_flights(n):
        """Download flights preview CSV."""
        if _flights_cache is None:
            return no_update
        df = _flights_cache.head(100).to_pandas()
        return dcc.send_data_frame(df.to_csv, "flights_preview.csv", index=False)
