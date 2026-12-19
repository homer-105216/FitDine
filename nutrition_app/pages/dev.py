"""開發用資料檢查頁（/dev/data）：確認各資料集都能正確載入，並列出筆數。"""

from dash import dcc, html

from ..data import load_foods, load_restaurants
from ..data.dishes import load_dishes


def render(page, params, ctx):
    if page.path == "/dev/qrcodes":
        from .stamps import qrcode_sheet

        return qrcode_sheet()
    foods = load_foods()
    restaurants = load_restaurants()
    dishes = load_dishes()
    rows = [("食藥署食品營養成分：食材", f"{len(foods):,} 筆，{foods['category'].nunique()} 類"),
            ("高雄健康餐廳", f"{len(restaurants):,} 家，{restaurants['district'].nunique()} 個行政區")]
    for category, count in restaurants["category"].value_counts().items():
        rows.append((f"　{category}", f"{count:,} 家"))
    rows.append(("便當菜色＋常見餐點", f"{len(dishes):,} 道"))
    return html.Section(
        [html.H2("資料檢查（開發用）"),
         html.Table([html.Tr([html.Td(label), html.Td(value)]) for label, value in rows], className="data-table"),
         dcc.Link("列印店家 QR Code", href="/dev/qrcodes", className="btn btn-small")],
        className="card stack-tight",
    )
