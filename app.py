# app.py
from dash import Dash, html, dcc, Input, Output, callback
import dash_bootstrap_components as dbc

from layout import navbar, home
import flights_view

app = Dash(
    __name__,
    title="Dazzle Dash",
    external_stylesheets=[dbc.themes.DARKLY],
    suppress_callback_exceptions=True,
)
server = app.server

app.layout = html.Div([
    dcc.Location(id="url"),
    html.Div(id="nav"),
    html.Div(id="page")
])

@callback(
    Output("nav","children"),
    Output("page","children"),
    Input("url","pathname")
)
def route(pathname: str):
    if pathname == "/flights":
        return navbar("/flights"), flights_view.build_layout()
    # default: home
    return navbar("/"), home()

# Register callbacks from flights_view
flights_view.register_callbacks(app)

if __name__ == "__main__":
    app.run(debug=False)
