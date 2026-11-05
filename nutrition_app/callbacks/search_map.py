"""地圖搜尋的回呼（Wireflow 6、6.1、6.2、6.1.1）。"""

from dash import ALL, Input, Output, State, dcc, html, no_update

from .. import auth
from ..components import choice_id
from ..data import get_place, menu_for, query_places
from ..intake import add_log, default_meal
from ..pages.search_map import kind_value, known, map_view, place_list, search_results
from .intake import clicked_value
from .onboarding import error_list

# 瀏覽器定位：取得位置後用 set_props 寫入 user-location，並切換到「我的附近」
LOCATE_JS = """
function (n_clicks) {
    if (!n_clicks) { return window.dash_clientside.no_update; }
    if (!navigator.geolocation) { return "這個瀏覽器不支援定位，請改選城市"; }
    navigator.geolocation.getCurrentPosition(
        function (pos) {
            window.dash_clientside.set_props("user-location", {
                data: {lat: pos.coords.latitude, lon: pos.coords.longitude, accuracy: pos.coords.accuracy}
            });
            // 切換到「我的附近」：模擬點擊該選項按鈕（id 為 Dash 依鍵名排序後的 JSON 字串）
            var nearButton = document.getElementById('{"group":"map-city","type":"choice","value":"near"}');
            if (nearButton && !nearButton.classList.contains("is-selected")) { nearButton.click(); }
            window.dash_clientside.set_props("locate-status", {
                children: "已取得你的位置（誤差約 " + Math.round(pos.coords.accuracy) + " 公尺）"
            });
        },
        function (err) {
            window.dash_clientside.set_props("locate-status", {
                children: "無法取得位置：" + err.message + "。請允許瀏覽器使用位置，或改選城市"
            });
        },
        {enableHighAccuracy: true, timeout: 10000, maximumAge: 300000}
    );
    return "定位中…";
}
"""


def register_callbacks(app):
    app.clientside_callback(
        LOCATE_JS,
        Output("locate-status", "children"),
        Input("locate-btn", "n_clicks"),
        prevent_initial_call=True,
    )

    # ---------------- 6 地圖 ----------------
    @app.callback(
        Output("map-graph", "figure"),
        Output("map-list", "children"),
        Output("map-heading", "children"),
        Input(choice_id("map-city"), "data"),
        Input(choice_id("map-kind"), "data"),
        Input("user-location", "data"),
    )
    def update_map(city, kind, location):
        return map_view(city, location, kind)

    @app.callback(
        Output("url", "pathname", allow_duplicate=True),
        Input("map-graph", "clickData"),
        prevent_initial_call=True,
    )
    def open_store(click):
        points = (click or {}).get("points") or []
        customdata = points[0].get("customdata") if points else None
        if not customdata or not isinstance(customdata, (list, tuple)):
            return no_update  # 點到「你的位置」標記
        return f"/restaurant/{customdata[0]}"

    # ---------------- 6.1 附近店家 ----------------
    @app.callback(
        Output("nearby-list", "children"),
        Input(choice_id("nearby-city"), "data"),
        Input(choice_id("nearby-kind"), "data"),
        Input(choice_id("nearby-sort"), "data"),
        Input("user-location", "data"),
    )
    def update_nearby(city, kind, sort, location):
        frame = query_places(city or None, location=location, sort=sort, kind=kind_value(kind))
        note = None
        if sort == "distance" and not location:
            note = html.P(["尚未取得你的位置，先依行政區排列。可到", dcc.Link("地圖", href="/map", className="link"),
                           "按「定位」。"], className="muted small")
        return [note, place_list(frame)]

    # ---------------- 6.2 搜尋 ----------------
    @app.callback(
        Output("place-results", "children"),
        Input("place-search", "value"),
        State("user-location", "data"),
        prevent_initial_call=True,
    )
    def update_search(keyword, location):
        return search_results(keyword, location)

    # ---------------- 6.1.1 菜單加入紀錄 ----------------
    @app.callback(
        Output("menu-add-error", "children"),
        Output("url", "pathname", allow_duplicate=True),
        Input({"type": "menu-add", "index": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def add_menu_item(_clicks):
        key = clicked_value()
        user_id = auth.current_user_id()
        if key is None:
            return no_update, no_update
        if user_id is None:
            return error_list(["登入已逾時，請重新登入"]), no_update
        place_id, _, index = str(key).rpartition("|")
        items = menu_for(place_id)
        if not index.isdigit() or int(index) >= len(items):
            return error_list(["找不到這個品項"]), no_update
        item = items[int(index)]
        nutrients = {key: item[key] if known(item.get(key)) else 0 for key in
                     ("kcal", "protein_g", "fat_g", "carbs_g", "fiber_g", "sodium_mg", "sugar_g")}
        place = get_place(place_id) or {"name": ""}
        add_log(user_id, meal=default_meal(), name=f"{item['item']}（{place['name']}）", nutrients=nutrients,
                source="manual")
        return None, "/intake"
