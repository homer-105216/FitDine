"""營養目標（Wireflow 7）、通知（7.1）、營養目標達成（7.1.1）。

互動邏輯在 callbacks/goals.py。7 天趨勢每天下方顯示當天的吉祥物（F5）。
"""

from dash import dcc, html

from ..components import icon, page_placeholder
from ..goals import build_notifications, is_achieved, mascot_state
from datetime import timedelta

from ..intake import daily_series, list_logs, today
from ..nutrition import GOALS, NUTRIENT_RULES, summarize_intake
from ..profiles import get_current_target, get_profile, get_target_history
from .intake import WEEKDAYS, fmt, nutrient_bar

# 調整目標表單：欄位 → (最小值, 最大值)
TARGET_LIMITS = {
    "kcal": (800, 6000),
    "protein_g": (10, 400),
    "fat_g": (10, 300),
    "carbs_g": (20, 800),
    "fiber_g": (5, 100),
    "sodium_mg": (500, 6000),
    "sugar_g": (5, 200),
}
NOTE_ICONS = {"achieved": "goals", "warning": "bell", "reminder": "bell", "streak": "intake"}


def no_target() -> html.Div:
    return html.Div([html.P("尚未設定營養目標"), dcc.Link("填寫基本資料", href="/onboarding/profile", className="btn")],
                    className="card")


# --------------------------------------------------------------------------
# 7 營養目標
# --------------------------------------------------------------------------
def week_chart(user_id: int, target) -> html.Section:
    """本週（週一～週日）熱量達成率（100% 為目標線），每天下方是當天的吉祥物。"""
    target_kcal = target.kcal
    now = today()
    monday = now - timedelta(days=now.weekday())
    series = daily_series(user_id, 7, end=monday + timedelta(days=6))
    bars = []
    for day, totals, count in series:
        mascot = mascot_state(summarize_intake([totals], target), bool(count)) if count else None
        ratio = totals["kcal"] / target_kcal if target_kcal else 0
        status = "empty" if not count else "over" if ratio > 1.1 else "reached" if ratio >= 0.9 else "remaining"
        when = " is-today" if day == now else " is-future" if day > now else ""
        bars.append(html.Div(
            [
                html.Span(f"{ratio:.0%}" if count else "—", className="week-value"),
                html.Div(html.Div(className=f"week-fill status-{status}",
                                  style={"height": f"{min(ratio, 1.5) / 1.5 * 100:.0f}%"}),
                         className="week-track"),
                html.Span(WEEKDAYS[day.weekday()], className="week-day"),
                html.Span(f"{day.month}/{day.day}", className="week-date"),
                html.Img(src=mascot.png, alt=mascot.label, title=mascot.label, className="week-mascot")
                if mascot else html.Span(className="week-mascot is-empty"),
            ],
            className="week-col" + when,
            title=f"{day.month}/{day.day}：{totals['kcal']:,.0f} kcal",
        ))
    days = sum(1 for _day, _totals, count in series if count)
    return html.Section(
        [
            html.Div([html.H3("本週熱量"), html.Span(f"{monday.month}/{monday.day}～{(monday + timedelta(days=6)).month}/"
                                                 f"{(monday + timedelta(days=6)).day}・已記錄 {days} 天", className="muted")],
                     className="section-head-inline"),
            html.Div(bars, className="week-chart"),
            html.P("固定顯示週一到週日，底色標示今天。虛線為目標（100%）；綠色為達成（±10%），紅色為超過。下方吉祥物："
                   "進化怪獸＝當天目標達成、粉紅小豬＝熱量超過 110%、小怪獸＝成長中。", className="field-hint"),
        ],
        className="card",
    )


def target_card(user_id: int, target) -> html.Section:
    history = get_target_history(user_id)
    latest = history[-1] if history else {}
    source = "自訂目標" if latest.get("source") == "manual" else "系統建議"
    profile = get_profile(user_id)
    rows = [
        html.Div([html.Span(label), html.Strong(fmt(getattr(target, key), unit)),
                  html.Span({"limit": "上限", "minimum": "至少"}.get(kind, "目標"), className="muted")],
                 className="target-row")
        for key, (label, unit, kind) in NUTRIENT_RULES.items()
    ]
    goal_text = f"{GOALS[profile.goal][0]}・體重 {fmt(profile.weight_kg, 'kg')}・BMI {profile.bmi}" if profile else ""
    return html.Section(
        [
            html.Div([html.H3("每日目標"), html.Span(source, className="chip")], className="section-head-inline"),
            html.P(f"{goal_text}・設定於 {latest.get('created_at', '')[:10]}", className="muted small"),
            html.Div(rows, className="target-grid"),
        ],
        className="card",
    )


def adjust_form(target) -> html.Details:
    fields = []
    for key, (low, high) in TARGET_LIMITS.items():
        label, unit, _kind = NUTRIENT_RULES[key]
        fields.append(html.Label(
            [html.Span(f"{label}（{unit}）", className="field-label"),
             dcc.Input(id=f"goal-{key}", type="number", value=round(getattr(target, key)), min=low, max=high, step=1,
                       className="text-input")],
            className="field",
        ))
    return html.Details(
        [
            html.Summary([icon("edit"), html.Span("調整目標")]),
            html.Div(
                [
                    html.Div(fields, className="field-grid"),
                    html.Div(id="goal-error", className="form-error", role="alert"),
                    html.Div([html.Button("儲存自訂目標", id="goal-save", className="btn"),
                              html.Button("恢復系統建議", id="goal-reset", className="btn btn-outline")],
                             className="button-row"),
                ],
                className="stack manual-body",
            ),
        ],
        className="card manual-card",
    )


def weight_form(user_id: int) -> html.Details:
    profile = get_profile(user_id)
    return html.Details(
        [
            html.Summary([icon("user"), html.Span("更新體重，重新計算目標")]),
            html.Div(
                [
                    html.Label([html.Span("目前體重（公斤）", className="field-label"),
                                dcc.Input(id="weight-input", type="number", min=30, max=300, step=0.1,
                                          value=profile.weight_kg if profile else None, className="text-input")],
                               className="field"),
                    html.P("系統會依新體重重新計算建議值；若目前是自訂目標，會被系統建議取代。", className="field-hint"),
                    html.Div(id="weight-error", className="form-error", role="alert"),
                    html.Button("更新並重新計算", id="weight-save", className="btn btn-block"),
                ],
                className="stack manual-body",
            ),
        ],
        className="card manual-card",
    )


def history_card(user_id: int) -> html.Section | None:
    history = get_target_history(user_id)
    if len(history) < 2:
        return None
    rows = [
        html.Div([html.Span(item["created_at"][:10]),
                  html.Span("自訂" if item["source"] == "manual" else "系統", className="chip"),
                  html.Strong(f"{item['kcal']:,.0f} kcal"),
                  html.Span(f"蛋白質 {item['protein_g']:,.0f} g", className="muted")],
                 className="history-row")
        for item in reversed(history[-6:])
    ]
    return html.Section([html.H3("目標變更紀錄"), html.Div(rows, className="history-list")], className="card")


def goals_body(user_id: int, message: str | None = None) -> html.Div:
    """營養目標頁內容；調整或更新體重後整塊重新產生。"""
    target = get_current_target(user_id)
    if target is None:
        return no_target()
    summary = summarize_intake(list_logs(user_id), target)
    achieved = is_achieved(summary)
    return html.Div(
        [
            html.Div(message, className="form-message") if message else None,
            dcc.Link([icon("goals"), html.Span("今天的營養目標達成了！"), html.Span("查看", className="link")],
                     href="/goals/achieved", className="achieved-banner") if achieved else None,
            html.Section(
                [html.Div([html.H3("今日進度"), dcc.Link("看紀錄", href="/intake", className="link")],
                          className="section-head-inline")]
                + [nutrient_bar(key, item) for key, item in summary.items()],
                className="card bars-card",
            ),
            week_chart(user_id, target),
            target_card(user_id, target),
            adjust_form(target),
            weight_form(user_id),
            history_card(user_id),
            html.P("建議值依 Mifflin-St Jeor 公式與國人膳食營養素參考攝取量計算，僅供參考，不取代醫師或營養師建議。",
                   className="field-hint"),
        ],
        className="stack",
    )


# --------------------------------------------------------------------------
# 7.1 通知
# --------------------------------------------------------------------------
def notifications_page(user_id: int) -> html.Div:
    target = get_current_target(user_id)
    if target is None:
        return no_target()
    notes = build_notifications(user_id, target)
    if not notes:
        return html.Div([html.P("目前沒有通知", className="empty-hint"),
                         html.P("記錄飲食後，這裡會提醒你目標進度與需要注意的營養素。", className="muted")],
                        className="card empty-card")
    return html.Div(
        [
            dcc.Link(
                [html.Span(icon(NOTE_ICONS[note.kind]), className=f"note-icon note-{note.kind}"),
                 html.Div([html.Strong(note.title), html.Span(note.body, className="food-sub")], className="food-main")],
                href=note.href,
                className=f"note-row note-row-{note.kind}",
            )
            for note in notes
        ],
        className="note-list",
    )


# --------------------------------------------------------------------------
# 7.1.1 營養目標達成
# --------------------------------------------------------------------------
def achieved_page(user_id: int) -> html.Div:
    target = get_current_target(user_id)
    if target is None:
        return no_target()
    summary = summarize_intake(list_logs(user_id), target)
    if is_achieved(summary):
        return html.Section(
            [
                html.Span(icon("check"), className="celebrate-icon"),
                html.H2("營養目標達成！"),
                html.P(f"今天攝取 {summary['kcal']['consumed']:,.0f} kcal、蛋白質 {summary['protein_g']['consumed']:,.0f} g，"
                       "都在目標範圍內。", className="muted"),
                dcc.Link("太棒了", href="/goals", className="btn btn-block"),
            ],
            className="card celebrate",
        )
    left = [f"{item['label']}還差 {fmt(item['remaining'], item['unit'])}"
            for key, item in summary.items() if key in {"kcal", "protein_g"} and item["status"] == "remaining"]
    over = [f"{item['label']}已超過{'上限' if item['kind'] == 'limit' else '目標'}"
            for item in summary.values() if item["status"] == "over"]
    return html.Section(
        [
            html.Span(icon("goals"), className="celebrate-icon pending"),
            html.H2("今天還沒達標"),
            html.Ul([html.Li(text) for text in left + over]) if left or over else None,
            dcc.Link("去記錄飲食", href="/intake", className="btn btn-block"),
        ],
        className="card celebrate",
    )


def render(page, params, ctx):
    user_id = ctx["user_id"]
    if page.path == "/goals":
        return html.Div(goals_body(user_id), id="goals-body")
    if page.path == "/notifications":
        return notifications_page(user_id)
    if page.path == "/goals/achieved":
        return achieved_page(user_id)
    return page_placeholder(page, params, ctx)
