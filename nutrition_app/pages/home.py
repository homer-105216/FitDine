"""首頁 Home Hub（Wireflow 5）：問候、今日攝取摘要、六個功能入口。"""

from datetime import datetime
from zoneinfo import ZoneInfo

from dash import dcc, html

from ..components import hub_tiles
from ..friends import incoming_requests
from ..goals import build_notifications
from ..intake import daily_totals
from ..profiles import get_current_target, get_profile


def greeting() -> str:
    hour = datetime.now(ZoneInfo("Asia/Taipei")).hour
    if 5 <= hour < 11:
        return "早安"
    if 11 <= hour < 18:
        return "午安"
    return "晚安"


def render(page, params, ctx):
    user_id = ctx.get("user_id")
    profile = get_profile(user_id) if user_id else None
    target = get_current_target(user_id) if user_id else None
    consumed = round(daily_totals(user_id)["kcal"]) if user_id else 0
    target_text = f"{target.kcal:,.0f}" if target else "—"
    percent = min(consumed / target.kcal * 100, 100) if target and target.kcal else 0
    over = bool(target and consumed > target.kcal)

    return html.Div(
        [
            html.Section(
                [
                    html.P(f"{greeting()} 👋", className="muted greeting"),
                    html.H2(profile.name if profile else "你好", className="greeting-name"),
                    dcc.Link(
                        [
                            html.Div([html.Span("今日攝取"), html.Span(f"{consumed:,} / {target_text} kcal")],
                                     className="summary-row"),
                            html.Div(html.Div(className="progress-fill", style={"width": f"{percent:.0f}%"}),
                                     className="progress"),
                        ],
                        href="/intake",
                        className="summary-card is-over" if over else "summary-card",
                    ),
                ],
                className="home-head",
            ),
            hub_tiles({"/notifications": len(build_notifications(user_id, target)) if target else 0,
                       "/social": len(incoming_requests(user_id)) if user_id else 0}),
        ],
        className="home",
    )
