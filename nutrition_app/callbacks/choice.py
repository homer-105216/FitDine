"""選項按鈕組（components.choice_group）的點擊處理。

使用 clientside 回呼：在瀏覽器直接更新選取狀態與 Store 的值，不需要經過伺服器。
所有選項按鈕組共用這一個回呼（以 MATCH 對應同一組）。
"""

from dash import ALL, MATCH, Input, Output, State

CHOICE_JS = """
function (clicks, ids, current) {
    var noUpdate = window.dash_clientside.no_update;
    var triggered = window.dash_clientside.callback_context.triggered;
    if (!triggered.length || !triggered[0].value) { return [noUpdate, noUpdate]; }
    var prop = triggered[0].prop_id;
    var clicked = JSON.parse(prop.slice(0, prop.lastIndexOf("."))).value;
    var next;
    if (Array.isArray(current)) {
        next = current.indexOf(clicked) >= 0
            ? current.filter(function (v) { return v !== clicked; })
            : current.concat([clicked]);
    } else {
        if (clicked === current) { return [noUpdate, noUpdate]; }
        next = clicked;
    }
    var selected = Array.isArray(next) ? next : [next];
    return [next, ids.map(function (id) {
        return selected.indexOf(id.value) >= 0 ? "choice-btn is-selected" : "choice-btn";
    })];
}
"""


def register_callbacks(app):
    app.clientside_callback(
        CHOICE_JS,
        Output({"type": "choice-value", "group": MATCH}, "data"),
        Output({"type": "choice", "group": MATCH, "value": ALL}, "className"),
        Input({"type": "choice", "group": MATCH, "value": ALL}, "n_clicks"),
        State({"type": "choice", "group": MATCH, "value": ALL}, "id"),
        State({"type": "choice-value", "group": MATCH}, "data"),
        prevent_initial_call=True,
    )
