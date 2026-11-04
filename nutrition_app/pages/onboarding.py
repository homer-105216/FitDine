"""帳號登入流程頁面（Wireflow 1 歡迎、2 登入、2.1 忘記密碼、2.2 註冊、3 基本資料）。

互動邏輯在 callbacks/onboarding.py。
"""

from datetime import date

from dash import dcc, html

from ..components import icon
from ..config import APP_TITLE
from ..nutrition import ACTIVITY_LEVELS, GOALS, MIN_AGE, SEXES, macro_energy_ratio
from ..profiles import get_profile

HEALTH_OPTIONS = ["高血壓", "糖尿病", "高血脂", "腎臟疾病", "痛風"]


def field(label: str, control, hint: str | None = None) -> html.Label:
    children = [html.Span(label, className="field-label"), control]
    if hint:
        children.append(html.Span(hint, className="field-hint"))
    return html.Label(children, className="field")


def text_input(id_: str, placeholder: str, type_: str = "text", autocomplete: str = "off", **kwargs) -> dcc.Input:
    return dcc.Input(id=id_, type=type_, placeholder=placeholder, autoComplete=autocomplete,
                     className="text-input", debounce=False, **kwargs)


def error_box(id_: str) -> html.Div:
    return html.Div(id=id_, className="form-error", role="alert")


def auth_header(icon_name: str, title: str, subtitle: str | None = None) -> html.Div:
    return html.Div(
        [html.Span(icon(icon_name), className="auth-icon"), html.H2(title),
         html.P(subtitle, className="muted") if subtitle else None],
        className="auth-head",
    )


# --------------------------------------------------------------------------
# 各頁面
# --------------------------------------------------------------------------
def welcome() -> html.Section:
    return html.Section(
        [
            html.Div(
                [html.Span(icon("heart"), className="welcome-logo"),
                 html.H2(APP_TITLE),
                 html.P("吃得對，活得好", className="muted")],
                className="welcome-hero",
            ),
            html.Div(
                [dcc.Link("登入", href="/login", className="btn btn-block"),
                 dcc.Link("註冊", href="/signup", className="btn btn-block btn-outline")],
                className="welcome-actions",
            ),
        ],
        className="auth-card welcome",
    )


def login() -> html.Section:
    return html.Section(
        [
            auth_header("user", "登入", "歡迎回來"),
            field("電子郵件", text_input("login-email", "you@example.com", "email", "email")),
            field("密碼", text_input("login-password", "請輸入密碼", "password", "current-password")),
            error_box("login-error"),
            html.Button("登入", id="login-submit", className="btn btn-block"),
            dcc.Link("忘記密碼？", href="/forgot-password", className="link-center"),
            html.P(["還沒有帳號？", dcc.Link("註冊", href="/signup", className="link")], className="auth-foot"),
        ],
        className="auth-card",
    )


def signup() -> html.Section:
    return html.Section(
        [
            auth_header("user", "註冊", "建立帳號後，接著填寫基本資料"),
            field("電子郵件", text_input("signup-email", "you@example.com", "email", "email")),
            field("密碼", text_input("signup-password", "至少 8 個字元，含英文與數字", "password", "new-password")),
            field("確認密碼", text_input("signup-confirm", "再輸入一次密碼", "password", "new-password")),
            error_box("signup-error"),
            html.Button("註冊", id="signup-submit", className="btn btn-block"),
            html.P(["已經有帳號？", dcc.Link("登入", href="/login", className="link")], className="auth-foot"),
        ],
        className="auth-card",
    )


def forgot_password() -> html.Section:
    return html.Section(
        [
            auth_header("bell", "重設密碼", "輸入註冊時的電子郵件，我們會寄送重設連結"),
            field("電子郵件", text_input("forgot-email", "you@example.com", "email", "email")),
            html.Div(id="forgot-message", className="form-message", role="status"),
            html.Button("寄送驗證信", id="forgot-submit", className="btn btn-block"),
            html.P(["想起密碼了？", dcc.Link("返回登入", href="/login", className="link")], className="auth-foot"),
        ],
        className="auth-card",
    )


def profile_form(user_id: int | None) -> html.Section:
    """基本資料（Wireflow 3）：身體資料、活動量、目標、健康狀況。已有資料時預先帶入。"""
    existing = get_profile(user_id) if user_id else None
    today = date.today()
    latest_birth = date(today.year - MIN_AGE, today.month, min(today.day, 28))

    def option_cards(options: dict, with_desc: bool):
        return [
            {
                "label": html.Span(
                    [html.Strong(values[0]), html.Span(values[1], className="option-desc") if with_desc else None],
                    className="option-text",
                ),
                "value": key,
            }
            for key, values in options.items()
        ]

    form = html.Div(
        [
            html.Fieldset(
                [
                    html.Legend("身體資料"),
                    field("姓名或暱稱", text_input("profile-name", "例如：小明", value=existing.name if existing else None)),
                    field("性別", dcc.RadioItems(
                        id="profile-sex",
                        options=[{"label": label, "value": key} for key, label in SEXES.items()],
                        value=existing.sex if existing else None,
                        className="segmented", inputClassName="segmented-input", labelClassName="segmented-label",
                    )),
                    field("生日", dcc.DatePickerSingle(
                        id="profile-birth",
                        date=existing.birth_date if existing else None,
                        max_date_allowed=latest_birth,
                        initial_visible_month=existing.birth_date if existing else date(today.year - 30, 1, 1),
                        display_format="YYYY/MM/DD",
                        placeholder="選擇日期",
                        className="date-input",
                    ), hint=f"建議值以 {MIN_AGE} 歲以上成人為準"),
                    html.Div(
                        [field("身高（公分）", text_input("profile-height", "170", "number", min=100, max=250, step=0.1,
                                                         value=existing.height_cm if existing else None)),
                         field("體重（公斤）", text_input("profile-weight", "60", "number", min=30, max=300, step=0.1,
                                                         value=existing.weight_kg if existing else None))],
                        className="field-row",
                    ),
                ],
                className="form-section",
            ),
            html.Fieldset(
                [
                    html.Legend("生活習慣"),
                    dcc.RadioItems(
                        id="profile-activity", options=option_cards(ACTIVITY_LEVELS, True),
                        value=existing.activity_level if existing else None,
                        className="option-list", inputClassName="option-input", labelClassName="option-card",
                    ),
                ],
                className="form-section",
            ),
            html.Fieldset(
                [
                    html.Legend("你的目標"),
                    dcc.RadioItems(
                        id="profile-goal",
                        options=[{"label": html.Strong(label), "value": key} for key, (label, *_rest) in GOALS.items()],
                        value=existing.goal if existing else None,
                        className="option-list option-row", inputClassName="option-input", labelClassName="option-card",
                    ),
                ],
                className="form-section",
            ),
            html.Fieldset(
                [
                    html.Legend("健康狀況（選填）"),
                    dcc.Checklist(
                        id="profile-health", options=HEALTH_OPTIONS,
                        value=existing.health_notes if existing else [],
                        className="chip-select", inputClassName="chip-input", labelClassName="chip-label",
                    ),
                    html.P("系統建議值不會依疾病調整，有慢性疾病者請遵循醫師或營養師建議。", className="field-hint"),
                ],
                className="form-section",
            ),
            error_box("profile-error"),
            html.Button("下一步", id="profile-submit", className="btn btn-block"),
        ],
        id="profile-form",
    )
    return html.Section(
        [auth_header("user", "基本資料", "幫你計算每日營養目標"), form, html.Div(id="profile-result")],
        className="auth-card auth-card-wide",
    )


def target_result(profile, target) -> html.Div:
    """填完基本資料後顯示計算結果（構想 1：客製化飲食目標）。"""
    ratio = macro_energy_ratio(target)
    macro_rows = [
        ("蛋白質", target.protein_g, "g", ratio.get("protein_g", 0)),
        ("脂肪", target.fat_g, "g", ratio.get("fat_g", 0)),
        ("碳水化合物", target.carbs_g, "g", ratio.get("carbs_g", 0)),
    ]
    goal_label = GOALS[profile.goal][0]
    return html.Div(
        [
            html.P(f"{profile.name}，依你的資料（BMI {profile.bmi}、{goal_label}）建議：", className="muted"),
            html.Div([html.Span(f"{target.kcal:,.0f}", className="result-kcal"), html.Span(" kcal / 天")],
                     className="result-hero"),
            html.Div(
                [
                    html.Div([html.Span(name), html.Strong(f"{value:,.0f} {unit}"), html.Span(f"{share:.0%}", className="muted")],
                             className="result-macro")
                    for name, value, unit, share in macro_rows
                ],
                className="result-macros",
            ),
            html.Ul(
                [html.Li(f"膳食纖維至少 {target.fiber_g:,.0f} g"),
                 html.Li(f"鈉不超過 {target.sodium_mg:,.0f} mg"),
                 html.Li(f"添加糖不超過 {target.sugar_g:,.0f} g")],
                className="result-limits",
            ),
            html.P("之後可在「營養目標」頁自行調整。建議值僅供參考，不取代醫師或營養師建議。", className="field-hint"),
            dcc.Link("開始使用", href="/", className="btn btn-block"),
        ],
        className="result-card",
    )


def render(page, params, ctx):
    pages = {
        "/welcome": welcome,
        "/login": login,
        "/signup": signup,
        "/forgot-password": forgot_password,
    }
    if page.path == "/onboarding/profile":
        return profile_form(ctx.get("user_id"))
    return pages[page.path]()
