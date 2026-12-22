"""紀錄流程的回呼（F3 便當、調整攝取狀況；F4 成分面板、其它、AI 助手）。

「這一餐」的草稿存在 dcc.Store(id="meal-draft")。為了避免迴圈：
  - 便當盒畫面跟著草稿重畫（裡面只有移除按鈕，重畫時 n_clicks 為 0 不會觸發）
  - 調整攝取狀況的分區只在「新增、移除、套用成分」時重畫；拉桿只更新數字與合計
"""

from dash import ALL, Input, Output, State, ctx, html, no_update

from .. import auth
from ..ai_vision import LOW_CONFIDENCE, recognize_meal
from ..components import choice_group, choice_id, icon
from ..data.dishes import BENTO_TABS, GROUP_BY_KEY, food_group, get_dish, item_info
from ..data.foods import get_food
from ..data.restaurants import get_restaurant
from ..intake import MEALS, default_meal, delete_log, save_meal
from ..meal_draft import (MAX_PORTION, add_item, bento_layout, counted_items, ensure, get_item, grouped, new_draft, remove_item,
                          set_overrides, set_portion, set_position)
from ..pages.meal import (bento_box, bento_grid, bento_totals, detail_content, group_subtotal, item_label, other_grid,
                          picker_content, piece_toolbar, portion_sections, summary_panel)
from .intake import clicked_value
from .onboarding import error_list

MODAL_OPEN, MODAL_CLOSED = "modal is-open", "modal"
STEP = 0.25          # 便當盒「−／＋」每次調整的份數，也是最小份數


def _portion_outputs(draft):
    """調整攝取狀況頁：分區、便當預覽、營養合計。"""
    preview = bento_box(bento_layout(draft), compact=True) if (draft or {}).get("route") == "bento" else None
    return portion_sections(draft), preview, summary_panel(draft, auth.current_user_id())


def register_callbacks(app):
    # ---------------- 進入各頁時準備草稿 ----------------
    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Input("draft-init", "data"),
        State("meal-draft", "data"),
        prevent_initial_call="initial_duplicate",
    )
    def init_draft(init, draft):
        init = init or {}
        route = init.get("route")
        if init.get("new"):
            return new_draft(route or "bento", init.get("restaurant"))
        draft = ensure(draft, route)
        if init.get("restaurant") and get_restaurant(init["restaurant"]):
            draft = {**draft, "restaurant_id": init["restaurant"]}
        return draft

    # ---------------- F3.2 篩選便當菜色 ----------------
    @app.callback(
        Output("bento-box-wrap", "children"),
        Output("bento-next", "className"),
        Output("bento-restaurant", "children"),
        Output("piece-toolbar", "children"),
        Output("bento-totals", "children"),
        Input("meal-draft", "data"),
        Input("bento-selected", "data"),
    )
    def render_bento(draft, selected):
        draft = draft or new_draft()
        if selected and not get_item(draft, selected):
            selected = None
        ready = bool(draft.get("items"))
        restaurant = get_restaurant(draft.get("restaurant_id") or "")
        chip = (html.Div([icon("stamp"), html.Span(f"記錄在「{restaurant['name']}」的這一餐")], className="notice-card")
                if restaurant else None)
        return (bento_box(bento_layout(draft), interactive=True, selected=selected),
                "btn btn-block" if ready else "btn btn-block is-disabled", chip,
                piece_toolbar(draft, selected), bento_totals(draft))

    # 拖曳放大縮小（assets/bento.js 在放開時寫入 bento-resize）
    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Input("bento-resize", "data"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def resize_piece(change, draft):
        if not change or not draft or not get_item(draft, change.get("key")):
            return no_update
        return set_portion(draft, change["key"], max(float(change.get("portion") or 0), STEP))

    # 自由拖曳移動位置（assets/bento.js 在放開時寫入 bento-move）
    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Input("bento-move", "data"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def move_piece(change, draft):
        if not change or not draft or not get_item(draft, change.get("key")):
            return no_update
        return set_position(draft, change["key"], float(change.get("x", 50)), float(change.get("y", 50)))

    # 把菜色拖出便當盒（或湯碗）→ 移除（assets/bento.js 在放開時寫入 bento-drop）
    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("bento-selected", "data", allow_duplicate=True),
        Input("bento-drop", "data"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def drop_piece(change, draft):
        if not change or not draft or not get_item(draft, change.get("key")):
            return no_update, no_update
        return remove_item(draft, change["key"]), None

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Input({"type": "piece-step", "index": ALL}, "n_clicks"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def step_piece(_clicks, draft):
        value = clicked_value()
        if value is None or not draft:
            return no_update
        key, _, sign = value.rpartition("|")
        item = get_item(draft, key)
        if item is None:
            return no_update
        portion = float(item["portion"]) + (STEP if sign == "+" else -STEP)
        return set_portion(draft, key, min(max(portion, STEP), MAX_PORTION))

    @app.callback(
        Output("bento-grid", "children"),
        Input(choice_id("bento-tab"), "data"),
        prevent_initial_call=True,
    )
    def change_tab(tab):
        return bento_grid(tab if tab in BENTO_TABS else "主食")

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("bento-message", "children"),
        Output("bento-selected", "data", allow_duplicate=True),
        Input({"type": "bento-add", "index": ALL}, "n_clicks"),
        State("meal-draft", "data"),
        State(choice_id("bento-tab"), "data"),
        prevent_initial_call=True,
    )
    def bento_add(_clicks, draft, tab):
        dish_id = clicked_value()
        if dish_id is None:
            return no_update, no_update, no_update
        draft, error = add_item(ensure(draft, "bento"), "dish", dish_id, tab=tab, require_slot=True)
        # 新加入的菜自動選取，方便直接調整大小
        return draft, error, (no_update if error else draft["items"][-1]["key"])

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("bento-message", "children", allow_duplicate=True),
        Input({"type": "bento-remove", "index": ALL}, "n_clicks"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def bento_remove(_clicks, draft):
        key = clicked_value()
        if key is None or not draft:
            return no_update, no_update
        return remove_item(draft, key), None

    # ---------------- F3.3 調整攝取狀況 ----------------
    @app.callback(
        Output("portion-sections", "children"),
        Output("portion-preview", "children"),
        Output("portion-summary", "children"),
        Output("portion-meal-wrap", "children"),
        Input("draft-init", "data"),
        State("meal-draft", "data"),
    )
    def portion_init(_init, draft):
        meal = (draft or {}).get("meal") if (draft or {}).get("meal") in MEALS else default_meal()
        return (*_portion_outputs(draft), choice_group("portion-meal", MEALS, meal))

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output({"type": "portion-grams", "index": ALL}, "children"),
        Output({"type": "group-subtotal", "index": ALL}, "children"),
        Output("portion-preview", "children", allow_duplicate=True),
        Output("portion-summary", "children", allow_duplicate=True),
        Input({"type": "portion-slider", "index": ALL}, "value"),
        State({"type": "portion-slider", "index": ALL}, "id"),
        State({"type": "portion-grams", "index": ALL}, "id"),
        State({"type": "group-subtotal", "index": ALL}, "id"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def change_portion(values, slider_ids, gram_ids, subtotal_ids, draft):
        if not draft:
            return (no_update,) * 5
        for slider_id, value in zip(slider_ids, values):
            if value is not None:
                draft = set_portion(draft, slider_id["index"], value)
        sections = grouped(draft)
        by_key = {item["key"]: item for items in sections.values() for item in items}
        labels = [item_label(by_key[gid["index"]]) if gid["index"] in by_key else "" for gid in gram_ids]
        subtotals = [group_subtotal(sections.get(GROUP_BY_KEY.get(sid["index"]), [])) for sid in subtotal_ids]
        _, preview, summary = _portion_outputs(draft)
        return draft, labels, subtotals, preview, summary

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("portion-sections", "children", allow_duplicate=True),
        Output("portion-preview", "children", allow_duplicate=True),
        Output("portion-summary", "children", allow_duplicate=True),
        Input({"type": "portion-remove", "index": ALL}, "n_clicks"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def portion_remove(_clicks, draft):
        key = clicked_value()
        if key is None or not draft:
            return (no_update,) * 4
        draft = remove_item(draft, key)
        return (draft, *_portion_outputs(draft))

    # 「＋ 新增」選單
    @app.callback(
        Output("picker-modal", "children"),
        Output("picker-modal", "className"),
        Output("picker-group", "data"),
        Input({"type": "group-add", "index": ALL}, "n_clicks"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def open_picker(_clicks, draft):
        group = GROUP_BY_KEY.get(clicked_value())
        if group is None:
            return no_update, no_update, no_update
        return picker_content(group, draft), MODAL_OPEN, group

    @app.callback(
        Output("picker-modal", "className", allow_duplicate=True),
        Input("picker-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_picker(n):
        return MODAL_CLOSED if n else no_update

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("portion-sections", "children", allow_duplicate=True),
        Output("portion-preview", "children", allow_duplicate=True),
        Output("portion-summary", "children", allow_duplicate=True),
        Output("picker-modal", "className", allow_duplicate=True),
        Input("picker-confirm", "n_clicks"),
        State(choice_id("picker-choice"), "data"),
        State("picker-group", "data"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def confirm_picker(n, chosen, group, draft):
        if not n:
            return (no_update,) * 5
        draft = ensure(draft, "other")
        for dish_id in chosen or []:
            draft, _ = add_item(draft, "dish", dish_id, group=group)
        return (draft, *_portion_outputs(draft), MODAL_CLOSED)

    # 成分面板
    @app.callback(
        Output("detail-modal", "children"),
        Output("detail-modal", "className"),
        Output("detail-key", "data"),
        Input({"type": "portion-detail", "index": ALL}, "n_clicks"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def open_detail(_clicks, draft):
        key = clicked_value()
        if key is None:
            return no_update, no_update, no_update
        return detail_content(get_item(draft, key)), MODAL_OPEN, key

    @app.callback(
        Output("ing-preview", "children"),
        Input({"type": "ing-slider", "index": ALL}, "value"),
        Input(choice_id("ing-salt"), "data"),
        State({"type": "ing-slider", "index": ALL}, "id"),
        State("detail-key", "data"),
        State("meal-draft", "data"),
    )
    def preview_detail(values, salt, ids, key, draft):
        item = get_item(draft, key)
        if item is None:
            return None
        overrides = {slider_id["index"]: value for slider_id, value in zip(ids, values)}
        overrides["salt"] = salt or 1
        info = item_info({**item, "overrides": overrides})
        base = item_info({**item, "overrides": {}})
        if not info or not base:
            return None

        def cell(key_, label, unit):
            diff = info["nutrients"][key_] - base["nutrients"][key_]
            sign = "is-up" if diff > 0.5 else "is-down" if diff < -0.5 else ""
            return html.Div([html.Span(label, className="muted"), html.Strong(f"{info['nutrients'][key_]:,.0f} {unit}"),
                             html.Span(f"{diff:+,.0f}" if sign else "", className=f"diff {sign}")], className="ing-cell")

        return html.Div([cell("kcal", "熱量", "kcal"), cell("protein_g", "蛋白質", "g"), cell("fat_g", "脂肪", "g"),
                         cell("carbs_g", "碳水", "g"), cell("sodium_mg", "鈉", "mg")], className="ing-grid")

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("portion-sections", "children", allow_duplicate=True),
        Output("portion-preview", "children", allow_duplicate=True),
        Output("portion-summary", "children", allow_duplicate=True),
        Output("detail-modal", "className", allow_duplicate=True),
        Input("ing-save", "n_clicks"),
        Input("ing-reset", "n_clicks"),
        State({"type": "ing-slider", "index": ALL}, "value"),
        State({"type": "ing-slider", "index": ALL}, "id"),
        State(choice_id("ing-salt"), "data"),
        State("detail-key", "data"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def save_detail(save, reset, values, ids, salt, key, draft):
        if not (save or reset) or not draft or not key:
            return (no_update,) * 5
        if ctx.triggered_id == "ing-reset":
            overrides = {}
        else:
            overrides = {slider_id["index"]: round(float(value), 2) for slider_id, value in zip(ids, values)
                         if value is not None}
            overrides["salt"] = salt or 1
        draft = set_overrides(draft, key, overrides)
        return (draft, *_portion_outputs(draft), MODAL_CLOSED)

    @app.callback(
        Output("detail-modal", "className", allow_duplicate=True),
        Input("ing-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_detail(n):
        return MODAL_CLOSED if n else no_update

    # 確認送出
    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("url", "pathname", allow_duplicate=True),
        Output("url", "search", allow_duplicate=True),
        Output("portion-error", "children"),
        Input("portion-submit", "n_clicks"),
        State("meal-draft", "data"),
        State(choice_id("portion-meal"), "data"),
        prevent_initial_call=True,
    )
    def submit_meal(n, draft, meal):
        if not n:
            return no_update, no_update, no_update, no_update
        user_id = auth.current_user_id()
        if user_id is None:
            return no_update, no_update, no_update, error_list(["登入已逾時，請重新登入"])
        if not draft or not counted_items(draft):
            return no_update, no_update, no_update, error_list(["請至少新增一樣菜，並把份量調到 0 以上"])
        if meal not in MEALS:
            return no_update, no_update, no_update, error_list(["請選擇餐別"])
        if draft.get("editing"):
            delete_log(user_id, int(draft["editing"]))
        save_meal(user_id, draft, meal)
        return None, "/intake/done", "", None

    # ---------------- F4.2 其它 ----------------
    @app.callback(
        Output("other-grid", "children"),
        Input(choice_id("other-tab"), "data"),
        Input("other-search", "value"),
        Input("other-selected", "data"),
        prevent_initial_call=True,
    )
    def update_other(tab, keyword, selected):
        return other_grid(tab, keyword, selected)

    @app.callback(
        Output("other-selected", "data"),
        Input({"type": "other-pick", "index": ALL}, "n_clicks"),
        State("other-selected", "data"),
        prevent_initial_call=True,
    )
    def toggle_pick(_clicks, selected):
        key = clicked_value()
        if key is None:
            return no_update
        selected = list(selected or [])
        return [k for k in selected if k != key] if key in selected else selected + [key]

    @app.callback(
        Output("other-count", "children"),
        Output("other-next", "disabled"),
        Input("other-selected", "data"),
    )
    def count_picks(selected):
        count = len(selected or [])
        return (f"已選 {count} 樣" if count else "尚未選擇"), not count

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("url", "pathname", allow_duplicate=True),
        Output("url", "search", allow_duplicate=True),
        Input("other-next", "n_clicks"),
        State("other-selected", "data"),
        State("other-context", "data"),
        State("meal-draft", "data"),
        prevent_initial_call=True,
    )
    def other_next(n, selected, context, draft):
        if not n or not selected:
            return no_update, no_update, no_update
        context = context or {}
        ret = context.get("return")
        if ret == "bento":
            draft = ensure(draft, "bento")
        elif ret == "portion":
            draft = ensure(draft, "other")
        else:
            draft = ensure(draft, "other")
        tab = context.get("tab") if context.get("tab") in BENTO_TABS else None
        for key in selected:
            kind, _, item_id = key.partition(":")
            if ret == "portion" and context.get("group"):
                group = context["group"]
            elif kind == "food":
                food = get_food(item_id)
                group = food_group(food) if food else "其他"
            else:
                dish = get_dish(item_id)
                group = dish["group"] if dish else "其他"
            draft, _ = add_item(draft, kind, item_id, group=group, tab=tab, require_slot=(ret == "bento"))
        return draft, {"bento": "/intake/bento", "portion": "/intake/portion"}.get(ret, "/intake/portion"), ""

    # ---------------- F4.3 AI 助手（示範）----------------
    @app.callback(
        Output("ai-preview", "children"),
        Input("ai-upload", "contents"),
        prevent_initial_call=True,
    )
    def preview_photo(contents):
        if not contents:
            return None
        return html.Img(src=contents, alt="上傳的餐點照片", className="ai-photo")

    @app.callback(
        Output("ai-result", "children"),
        Output("ai-data", "data"),
        Input("ai-run", "n_clicks"),
        State("ai-upload", "contents"),
        prevent_initial_call=True,
    )
    def run_ai(n, contents):
        if not n:
            return no_update, no_update
        if not contents:
            return html.P("請先拍照或選擇一張餐點照片。", className="form-error"), no_update
        try:
            result = recognize_meal()
        except Exception:   # 之後串接 API 時：逾時或回傳格式錯誤
            return html.P("辨識失敗，請改用便當盒或手動輸入。", className="form-error"), no_update
        rows = []
        for item in result["items"]:
            low = item["confidence"] < LOW_CONFIDENCE
            rows.append(html.Div(
                [html.Strong(item["name"]),
                 html.Span(f"信心 {item['confidence']:.0%}", className="muted small"),
                 html.Span("請確認", className="status-badge is-closing") if low else None],
                className="ai-row" + (" is-low" if low else "")))
        card = html.Div(
            [html.Div([html.H3("辨識結果"), html.Span("示範資料", className="chip")], className="section-head-inline"),
             html.P("看起來是一個便當：" if result["is_bento"] else "辨識到以下餐點：", className="muted"),
             *rows,
             html.P("下一步可以調整份量、新增或移除，確認後才會儲存。", className="field-hint"),
             html.Button("使用這個結果", id="ai-use", n_clicks=0, className="btn btn-block")],
            className="card stack-tight")
        return card, result

    @app.callback(
        Output("meal-draft", "data", allow_duplicate=True),
        Output("url", "pathname", allow_duplicate=True),
        Output("url", "search", allow_duplicate=True),
        Input("ai-use", "n_clicks"),
        State("ai-data", "data"),
        prevent_initial_call=True,
    )
    def use_ai(n, result):
        if not n or not result:
            return no_update, no_update, no_update
        draft = new_draft("bento" if result.get("is_bento") else "other")
        draft["route_label"] = "ai"
        for item in result["items"]:
            dish = get_dish(item.get("dish_id") or "")
            if dish is None:
                continue
            draft, _ = add_item(draft, "dish", dish["dish_id"])
            draft = set_portion(draft, draft["items"][-1]["key"], item.get("portion", 1))
        return draft, "/intake/portion", ""
