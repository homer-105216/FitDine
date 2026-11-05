"""交友系統（Wireflow 9 好友、9.1 好友排名）。

互動邏輯在 callbacks/social.py；資料與排名規則在 friends.py。
"""

from dash import dcc, html

from ..components import icon
from ..friends import get_friend_code, incoming_requests, list_friends, outgoing_requests, ranking

PRIVACY_NOTE = "好友只看得到你的名字、本週分數與記錄天數，看不到飲食明細與身體資料。"
SCORE_NOTE = ("本週分數＝最近 7 天每日分數的平均（未記錄為 0）。每日分數由「熱量接近目標的程度」"
              "與「蛋白質達成度」各占一半，吃太多或太少都會扣分。")


def avatar(name: str, small: bool = False) -> html.Span:
    return html.Span(name[:1], className="avatar avatar-sm" if small else "avatar")


def person_row(name: str, sub: str, actions) -> html.Div:
    return html.Div(
        [avatar(name, small=True),
         html.Div([html.Strong(name), html.Span(sub, className="food-sub")], className="food-main"),
         html.Div(actions, className="row-actions")],
        className="person-row",
    )


def small_button(label: str, id_: dict, variant: str = "") -> html.Button:
    return html.Button(label, id=id_, n_clicks=0, className=f"btn btn-small {variant}".strip())


# --------------------------------------------------------------------------
# 9 好友
# --------------------------------------------------------------------------
def ranking_preview(user_id: int) -> html.Section:
    rows = ranking(user_id)
    if len(rows) == 1:
        body = html.P("加入好友後，就能和朋友比較本週的飲食達成狀況。", className="muted")
    else:
        body = html.Div([rank_row(index, *row) for index, row in enumerate(rows[:3], start=1)], className="rank-list")
    return html.Section(
        [html.Div([html.H3("本週排名"), dcc.Link("完整排名", href="/social/ranking", className="link")],
                  className="section-head-inline"), body],
        className="card",
    )


def social_body(user_id: int, message: str | None = None, error: bool = False) -> html.Div:
    """好友頁主要內容；加好友、回覆邀請、移除後整塊重新產生。"""
    code = get_friend_code(user_id)
    incoming = incoming_requests(user_id)
    outgoing = outgoing_requests(user_id)
    friends = list_friends(user_id)
    return html.Div(
        [
            html.Section(
                [
                    html.Span("我的好友代碼", className="muted small"),
                    html.Div([html.Strong(code, className="friend-code"),
                              html.Button([icon("copy")], id="friend-code-copy", n_clicks=0, className="icon-btn",
                                          title="複製好友代碼")],
                             className="code-row"),
                    dcc.Store(id="friend-code", data=code),
                    html.P(id="friend-code-status", className="muted small", role="status"),
                    html.Div(
                        [dcc.Input(id="friend-query", type="text", placeholder="好友代碼或 Email",
                                   autoComplete="off", className="text-input", debounce=False),
                         html.Button("加好友", id="friend-add", n_clicks=0, className="btn")],
                        className="add-row",
                    ),
                    html.Div(message, className="form-error" if error else "form-message", role="status") if message else None,
                    dcc.Link([icon("social"), html.Span("還沒使用的朋友？邀請他加入")], href="/settings/invite",
                             className="link small icon-link"),
                ],
                className="card stack-tight",
            ),
            html.Section(
                [html.H3(f"好友邀請（{len(incoming)}）")]
                + [person_row(m.name, f"好友代碼 {m.code}", [
                    small_button("接受", {"type": "friend-accept", "index": request_id}),
                    small_button("婉拒", {"type": "friend-decline", "index": request_id}, "btn-outline"),
                ]) for request_id, m in incoming],
                className="card stack-tight",
            ) if incoming else None,
            ranking_preview(user_id),
            html.Section(
                [html.H3(f"我的好友（{len(friends)}）")]
                + ([person_row(m.name, f"好友代碼 {m.code}", [
                    small_button("移除", {"type": "friend-remove", "index": m.user_id}, "btn-outline btn-quiet"),
                ]) for m in friends] or [html.P("還沒有好友，輸入朋友的好友代碼開始吧。", className="muted")]),
                className="card stack-tight",
            ),
            html.Section(
                [html.H3(f"等待回覆（{len(outgoing)}）")]
                + [person_row(m.name, "已送出邀請", [
                    small_button("取消", {"type": "friend-cancel", "index": request_id}, "btn-outline btn-quiet"),
                ]) for request_id, m in outgoing],
                className="card stack-tight",
            ) if outgoing else None,
            html.P(PRIVACY_NOTE, className="field-hint"),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# 9.1 好友排名
# --------------------------------------------------------------------------
def rank_row(position: int, m, stats, is_me: bool) -> html.Div:
    medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(position, str(position))
    return html.Div(
        [
            html.Span(medal, className="rank-pos"),
            html.Div(
                [
                    html.Div([html.Strong(m.name + ("（我）" if is_me else "")), html.Strong(f"{stats.score} 分")],
                             className="bar-label"),
                    html.Div(html.Div(className="bar-fill", style={"width": f"{stats.score}%"}), className="bar"),
                    html.Span(f"達標 {stats.achieved_days} 天・記錄 {stats.logged_days} / 7 天", className="food-sub"),
                ],
                className="rank-main",
            ),
        ],
        className="rank-row is-me" if is_me else "rank-row",
    )


def ranking_page(user_id: int) -> html.Div:
    rows = ranking(user_id)
    return html.Div(
        [
            html.Section(
                [html.H3("本週排名（最近 7 天）"),
                 html.Div([rank_row(index, *row) for index, row in enumerate(rows, start=1)], className="rank-list")]
                + ([html.P("目前只有你自己，加好友一起比賽吧！", className="muted"),
                    dcc.Link("去加好友", href="/social", className="btn btn-small")] if len(rows) == 1 else []),
                className="card stack-tight",
            ),
            html.P(SCORE_NOTE, className="field-hint"),
            html.P(PRIVACY_NOTE, className="field-hint"),
        ],
        className="stack",
    )


def render(page, params, ctx):
    user_id = ctx["user_id"]
    if page.path == "/social/ranking":
        return ranking_page(user_id)
    return html.Div(social_body(user_id), id="social-body")
