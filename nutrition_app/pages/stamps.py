"""F2 到店集點：集點頁、掃描、集點結果、優惠券；以及開發用的店家 QR Code 列印頁。

互動邏輯在 callbacks/stamps.py；規則與資料存取在 stamps.py。
"""

import segno
from dash import dcc, html
from flask import request

from ..components import icon
from ..data.restaurants import load_restaurants
from ..stamps import (claim, claim_path, get_coupon, list_coupons, load_rewards, month_count, points_balance,
                      recent_stamps, short_code)

DEMO_NOTE = "優惠為課堂展示用，未與店家實際合作。"
STATUS_LABELS = {"unused": "未使用", "used": "已使用", "expired": "已過期"}


def qr_image(text: str, scale: int = 5) -> html.Img:
    return html.Img(src=segno.make(text, error="m").svg_data_uri(scale=scale, border=2), alt="QR Code",
                    className="qr-img")


# --------------------------------------------------------------------------
# F2 集點頁
# --------------------------------------------------------------------------
def points_card(user_id: int) -> html.Section:
    points = points_balance(user_id)
    rewards = load_rewards()
    upcoming = next((reward for reward in rewards if reward["points"] > points), None)
    progress = None
    if upcoming:
        progress = html.Div(
            [html.Div(html.Div(className="progress-fill", style={"width": f"{points / upcoming['points'] * 100:.0f}%"}),
                      className="progress"),
             html.Span(f"再集 {upcoming['points'] - points} 點可兌換「{upcoming['name']}」", className="small")],
            className="stack-tight")
    return html.Section(
        [html.Div([html.Span("目前點數"), html.Span(f"本月集點 {month_count(user_id)} 次", className="small")],
                  className="summary-row"),
         html.Div([html.Strong(str(points), className="points-number"), html.Span("點")], className="points-line"),
         progress,
         dcc.Link([icon("qr"), html.Span("掃描店家 QR Code 集點")], href="/stamps/scan", className="btn btn-block btn-light")],
        className="points-card stack-tight",
    )


def reward_list(user_id: int) -> html.Section:
    points = points_balance(user_id)
    rows = []
    for reward in load_rewards():
        enough = points >= reward["points"]
        rows.append(html.Div(
            [html.Span(icon("gift"), className="reward-icon"),
             html.Div([html.Strong(reward["name"]),
                       html.Span(f"{reward['points']} 點・兌換後 {reward['valid_days']} 天內有效", className="food-sub")],
                      className="food-main"),
             html.Button("兌換", id={"type": "redeem", "index": reward["reward_id"]}, n_clicks=0, disabled=not enough,
                         className="btn btn-small")],
            className="log-row reward-row"))
    return html.Section([html.H3("可兌換優惠"), *rows, html.P(DEMO_NOTE, className="field-hint")], className="card meal-card")


def coupon_list(user_id: int) -> html.Section | None:
    coupons = list_coupons(user_id)
    if not coupons:
        return None
    rows = [dcc.Link(
        [html.Div([html.Strong(coupon["reward"]["name"]),
                   html.Span(f"優惠碼 {coupon['code']}・{coupon['expires_at']} 到期", className="food-sub")],
                  className="food-main"),
         html.Span(STATUS_LABELS[coupon["status"]], className=f"status-badge coupon-{coupon['status']}")],
        href=f"/stamps/coupon/{coupon['id']}", className="food-row") for coupon in coupons]
    return html.Section([html.H3("我的優惠券"), html.Div(rows, className="food-list")], className="stack-tight")


def history_list(user_id: int) -> html.Section:
    stamps = recent_stamps(user_id)
    if not stamps:
        body = html.P("還沒有集點紀錄。到雷達找一家營業中的健康餐，用餐後掃描店內的 QR Code 就能集點！", className="muted")
    else:
        body = html.Div([dcc.Link(
            [html.Span(icon("stamp"), className="reward-icon"),
             html.Div([html.Strong(stamp["name"]), html.Span(stamp["stamped_at"][:16], className="food-sub")],
                      className="food-main"),
             html.Span("+1", className="plus-one")],
            href=f"/restaurant/{stamp['restaurant_id']}", className="food-row") for stamp in stamps], className="food-list")
    return html.Section([html.H3("集點紀錄"), body], className="stack-tight")


def stamps_page(user_id: int) -> html.Div:
    return html.Div(
        [
            dcc.Store(id="redeem-id"),
            points_card(user_id),
            html.Div(reward_list(user_id), id="reward-wrap"),
            coupon_list(user_id),
            history_list(user_id),
            html.Div(id="redeem-modal", className="modal"),
        ],
        className="stack",
    )


def redeem_content(reward: dict, points: int) -> list:
    return [html.Div(
        [html.H3("確認兌換"),
         html.P(f"要用 {reward['points']} 點兌換「{reward['name']}」嗎？兌換後剩 {points - reward['points']} 點。"),
         html.P(DEMO_NOTE, className="field-hint"),
         html.Div(id="redeem-error", className="form-error", role="alert"),
         html.Div([html.Button("取消", id="redeem-cancel", n_clicks=0, className="btn btn-small btn-outline"),
                   html.Button("確認兌換", id="redeem-confirm", n_clicks=0, className="btn btn-small")],
                  className="button-row")],
        className="modal-sheet stack-tight")]


# --------------------------------------------------------------------------
# F2.1 掃描
# --------------------------------------------------------------------------
def scan_page() -> html.Div:
    return html.Div(
        [
            dcc.Store(id="scan-start", data=1),
            html.Div(id="qr-reader", className="qr-reader"),
            html.P("開啟相機中…", id="scan-status", className="muted small", role="status"),
            html.Section(
                [html.H3("掃不到嗎？輸入店家代碼"),
                 html.P("店家代碼印在 QR Code 下方，例如 KH001-A1B2C3。", className="muted small"),
                 dcc.Input(id="stamp-code", type="text", placeholder="KH001-A1B2C3", className="text-input",
                           autoComplete="off"),
                 html.Div(id="stamp-code-error", className="form-error", role="alert"),
                 html.Button("集點", id="stamp-code-submit", n_clicks=0, className="btn btn-block")],
                className="card stack-tight",
            ),
            html.P("集點規則：店家營業中（或休息後 30 分鐘內）、同一家店每天 1 點、每人每天最多 3 點；"
                   "有開啟定位時需在店家 300 公尺內（開啟 Demo 時間時不檢查距離）。", className="field-hint"),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# F2.2 集點結果
# --------------------------------------------------------------------------
def claim_page(user_id: int, query: dict, location: dict | None) -> html.Div:
    result = claim(user_id, query.get("r", ""), query.get("t", ""), location)
    restaurant = result.restaurant
    if result.ok:
        return html.Div(
            [
                html.Section(
                    [html.Div("+1", className="stamp-burst"),
                     html.H2(result.message),
                     html.P(restaurant["name"], className="muted"),
                     html.P(f"目前共 {points_balance(user_id)} 點", className="points-line-small")],
                    className="card celebrate",
                ),
                html.P("要記錄這一餐嗎？", className="choice-title"),
                dcc.Link([icon("bento"), html.Span("記錄這一餐")],
                         href=f"/intake/bento?new=1&restaurant={restaurant['id']}", className="btn btn-block"),
                dcc.Link("先不用，回集點頁", href="/stamps", className="btn btn-block btn-outline"),
            ],
            className="stack",
        )
    return html.Div(
        [html.Section([html.Span(icon("stamp"), className="celebrate-icon pending"), html.H2("沒有集到點"),
                       html.P(result.message),
                       html.P(restaurant["name"], className="muted") if restaurant else None],
                      className="card celebrate"),
         dcc.Link("查看店家", href=f"/restaurant/{restaurant['id']}", className="btn btn-block btn-outline") if restaurant else None,
         dcc.Link("回集點頁", href="/stamps", className="btn btn-block")],
        className="stack",
    )


# --------------------------------------------------------------------------
# F2.3 優惠券
# --------------------------------------------------------------------------
def coupon_body(user_id: int, coupon_id: int) -> html.Div:
    coupon = get_coupon(user_id, coupon_id)
    if coupon is None:
        return html.Section([html.H2("找不到這張優惠券"), dcc.Link("回集點頁", href="/stamps", className="btn")], className="card")
    status = coupon["status"]
    return html.Div(
        [
            html.Section(
                [html.Span(STATUS_LABELS[status], className=f"status-badge coupon-{status}"),
                 html.H2(coupon["reward"]["name"]),
                 qr_image(coupon["code"], 6) if status == "unused" else None,
                 html.Div(coupon["code"], className="coupon-code" + ("" if status == "unused" else " is-void")),
                 html.P(f"兌換日 {coupon['created_at'][:10]}・{coupon['expires_at']} 到期", className="muted small"),
                 html.P(f"已於 {coupon['used_at'][:16]} 使用", className="muted small") if coupon["used_at"] else None,
                 html.P(DEMO_NOTE, className="field-hint")],
                className="card coupon-card stack-tight",
            ),
            html.Div(
                [html.Button("店員確認使用", id="coupon-use", n_clicks=0, className="btn btn-block"),
                 html.Div(
                     [html.P("確認後這張優惠券就不能再使用，請由店員按下。"),
                      html.Button("確定使用", id="coupon-confirm", n_clicks=0, className="btn btn-block")],
                     id="coupon-confirm-wrap", className="card stack-tight is-hidden")],
                className="stack-tight") if status == "unused" else None,
        ],
        className="stack",
    )


def coupon_page(user_id: int, coupon_id: str) -> html.Div:
    if not str(coupon_id).isdigit():
        return coupon_body(user_id, -1)
    return html.Div([dcc.Store(id="coupon-id", data=int(coupon_id)), html.Div(coupon_body(user_id, int(coupon_id)),
                                                                              id="coupon-body")])


# --------------------------------------------------------------------------
# 開發用：列印店家 QR Code
# --------------------------------------------------------------------------
def qrcode_sheet() -> html.Div:
    base = request.host_url.rstrip("/") if request else ""
    frame = load_restaurants().reset_index(drop=True).sort_values(["district", "id"])
    sections = []
    for district, group in frame.groupby("district", sort=False):
        cards = [html.Div([qr_image(base + claim_path(row["id"]), 3), html.Strong(row["name"]),
                           html.Span(short_code(row["id"]), className="qr-code-text")],
                          className="qr-card") for _, row in group.iterrows()]
        sections.append(html.Section([html.H3(f"{district}（{len(group)} 家）"), html.Div(cards, className="qr-grid")]))
    return html.Div(
        [html.Div([html.P(f"共 {len(frame)} 家。QR Code 內含網址 {base}/stamps/claim?r=…，需由同一個網站產生才有效。"
                          "可直接列印，或用另一支手機開啟本頁讓同學掃描。", className="muted small")],
                  className="card no-print"),
         *sections],
        className="stack qr-sheet",
    )


def render(page, params, ctx):
    user_id = ctx["user_id"]
    if page.path == "/stamps/scan":
        return scan_page()
    if page.path == "/stamps/claim":
        return claim_page(user_id, ctx.get("query") or {}, ctx.get("location"))
    if page.path == "/stamps/coupon/<id>":
        return coupon_page(user_id, params.get("id", ""))
    return stamps_page(user_id)
