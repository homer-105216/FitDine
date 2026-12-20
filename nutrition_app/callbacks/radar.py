"""F1 健康餐雷達的回呼。"""

from dash import ALL, Input, Output, State, ctx, no_update

from ..components import choice_id
from .. import demo_clock
from ..pages.radar import demo_status, picked_card, radar_view

# 瀏覽器定位：進入雷達頁時自動定位一次（已有位置就略過），按「重新定位」時強制重新定位。
# 結果寫入 user-location；失敗時寫入 {error: 訊息}，由伺服器端改用預設位置。
LOCATE_JS = """
function (auto, clicks, current) {
    var ctx = window.dash_clientside.callback_context;
    var byButton = ctx.triggered.length && ctx.triggered[0].prop_id.indexOf("locate-btn") === 0;
    if (!byButton && current && current.lat !== undefined) { return window.dash_clientside.no_update; }
    if (!navigator.geolocation) {
        window.dash_clientside.set_props("user-location", {data: {error: "這個瀏覽器不支援定位"}});
        return "";
    }
    navigator.geolocation.getCurrentPosition(
        function (pos) {
            window.dash_clientside.set_props("user-location", {
                data: {lat: pos.coords.latitude, lon: pos.coords.longitude, accuracy: pos.coords.accuracy}
            });
            window.dash_clientside.set_props("locate-status", {children: ""});
        },
        function (err) {
            window.dash_clientside.set_props("user-location", {data: {error: err.message || "未允許定位"}});
            window.dash_clientside.set_props("locate-status", {children: ""});
        },
        {enableHighAccuracy: true, timeout: 5000, maximumAge: 300000}
    );
    return "定位中…";
}
"""


def register_callbacks(app):
    app.clientside_callback(
        LOCATE_JS,
        Output("locate-status", "children"),
        Input("radar-autolocate", "data"),
        Input("locate-btn", "n_clicks"),
        State("user-location", "data"),
    )

    @app.callback(
        Output("radar-graph", "figure"),
        Output("radar-list", "children"),
        Output("radar-heading", "children"),
        Output("radar-location", "children"),
        Output("radar-alerts", "children"),
        Input(choice_id("radar-place"), "data"),
        Input(choice_id("radar-radius"), "data"),
        Input(choice_id("radar-cats"), "data"),
        Input(choice_id("radar-sort"), "data"),
        Input("user-location", "data"),
        Input("radar-tick", "n_intervals"),
        Input("demo-clock", "data"),
        prevent_initial_call=True,
    )
    def update_radar(place, radius, cats, sort_by, location, _tick, _demo):
        return radar_view(place, radius, cats, sort_by, location)

    @app.callback(
        Output("radar-picked", "children"),
        Input("radar-graph", "clickData"),
        prevent_initial_call=True,
    )
    def pick_store(click):
        points = (click or {}).get("points") or []
        customdata = points[0].get("customdata") if points else None
        if not customdata or not isinstance(customdata, (list, tuple)):
            return no_update   # 點到圓心（你的位置）
        return picked_card(customdata[0])

    # 沒有營業中的店時「擴大到 3 km」：模擬點擊半徑選項
    app.clientside_callback(
        """
        function (n) {
            if (!n) { return window.dash_clientside.no_update; }
            var button = document.getElementById('{"group":"radar-radius","type":"choice","value":"3000"}');
            if (button) { button.click(); }
            return window.dash_clientside.no_update;
        }
        """,
        Output("radar-expand", "title"),
        Input("radar-expand", "n_clicks"),
        prevent_initial_call=True,
    )


    # ---------------- Demo 時間 ----------------
    app.clientside_callback(
        "function (n, hidden) { return n ? !hidden : hidden; }",
        Output("demo-panel", "hidden"),
        Input("demo-toggle", "n_clicks"),
        State("demo-panel", "hidden"),
        prevent_initial_call=True,
    )

    @app.callback(
        Output("demo-clock", "data"),
        Output("demo-label", "children"),
        Output("demo-toggle", "className"),
        Output("demo-panel", "hidden", allow_duplicate=True),
        Output("demo-day", "value"),
        Output("demo-hour", "value"),
        Output("demo-minute", "value"),
        Input({"type": "demo-preset", "index": ALL}, "n_clicks"),
        Input("demo-apply", "n_clicks"),
        Input("demo-reset", "n_clicks"),
        State("demo-day", "value"),
        State("demo-hour", "value"),
        State("demo-minute", "value"),
        prevent_initial_call=True,
    )
    def change_demo_clock(_presets, _apply, _reset, day, hour, minute):
        trigger = ctx.triggered_id
        if not ctx.triggered or not ctx.triggered[0].get("value"):
            return (no_update,) * 7
        if isinstance(trigger, dict):
            demo_clock.set_preset(trigger["index"])
        elif trigger == "demo-apply":
            try:
                demo_clock.set_demo(int(day), f"{int(hour)}:{int(minute)}")
            except (TypeError, ValueError):
                return (no_update,) * 7
        else:
            demo_clock.clear_demo()
        now = demo_clock.store_now()
        text, css = demo_status()
        return {"t": now.isoformat(), "active": demo_clock.is_active()}, text, css, True, now.weekday(), now.hour, now.minute // 5 * 5
