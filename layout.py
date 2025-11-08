# layout.py
import dash_bootstrap_components as dbc
from dash import html

def navbar(active="/"):
    links = [
        dbc.NavLink("Home", href="/", active=active=="/", class_name="fw-bold"),
        dbc.NavLink("Flights", href="/flights", active=active=="/flights", class_name="fw-bold"),
    ]
    return dbc.Navbar(
        dbc.Container([
            dbc.NavbarBrand("✨ Dazzle Dash", class_name="fw-bold me-auto", style={"fontSize":"1.3rem"}),
            dbc.Nav(links, navbar=True, className="gap-3")
        ], fluid=True),
        color="dark", dark=True, sticky="top", class_name="shadow-sm"
    )

def home():
    return html.Div(className="wrap", children=[
        html.Div(className="hero", children=[
            html.H1("Dazzle Dash"),
            html.P("Interactive data storytelling for executive decision-making."),
            
            html.H3("What This App Shows"),
            html.Ul([
                html.Li("KPI cards: Total flights, average delays, cancellation rates at a glance."),
                html.Li("Airline performance: Which carriers are most reliable? Boxplots & trends."),
                html.Li("Routes & airports: Who flies where? Top corridors and hubs revealed."),
                html.Li("Time patterns: When do delays happen? Hourly heatmap × day of week."),
                html.Li("Delay distributions: How bad is it? Trimmed histograms for clarity."),
                html.Li("Data previews: Sanity-check the three CSVs right here."),
            ]),
            
            html.P([
                html.Strong("👉 Get started: "),
                "Place airlines.csv, airports.csv, and flights.csv in the ./data folder, then click ",
                html.Strong("Flights"),
                " above."
            ]),
            
            html.Hr(style={"borderColor": "#1f2937", "margin": "32px 0"}),
            html.P([
                html.Strong("Dataset: "),
                "2015 U.S. flight delays (5.8M rows). ",
                html.Strong("Sources: "),
                "Public/open data; no personal identifiers; aggregate only. ",
                html.Strong("Tool: "),
                "Polars (fast), Plotly (interactive), Dash (multi-page)."
            ], style={"color": "#9ca3af", "fontSize": "0.95rem"})
        ])
    ])
