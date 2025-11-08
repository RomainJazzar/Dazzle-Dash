import dash
from dash import html, dcc

dash.register_page(
    __name__,
    path="/",
    name="Home",
    title="Dazzle Dash · Home",
)

layout = html.Div(
    [
        html.H1("Dazzle Dash – Data Storytelling (Flights Only)"),
        html.P(
            "Data storytelling = turning raw numbers into a clear narrative. "
            "Here we focus on 2015 US flight delays to answer simple questions: "
            "Which airlines delay more? Which routes are busiest? When are flights most frequent?"
        ),
        html.Ul(
            [
                html.Li("Audience-first: short titles, clear legends, one idea per chart."),
                html.Li("Explainers under each graph (what, why, so-what)."),
                html.Li("Gentle interactivity without fragile callbacks."),
            ]
        ),
        html.Div(
            [
                dcc.Link("Open the Flights Dashboard →", href="/flights", className="btn"),
            ],
            className="cta",
        ),
    ],
    className="page",
)
