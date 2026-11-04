"""開發用資料檢查頁（/dev/data）：確認兩份資料集都能正確載入。"""

from dash import html

from ..config import TARGET_CITIES
from ..data import load_foods, load_restaurants


def render(page, params, ctx):
    restaurants, update_time = load_restaurants()
    foods = load_foods()
    rows = [("觀光資訊資料庫：全台店家", f"{len(restaurants):,} 家（更新 {update_time}）")]
    for city in TARGET_CITIES:
        in_city = restaurants["city"] == city
        rows.append((f"　{city}", f"{in_city.sum():,} 家，健康餐標記 {(in_city & restaurants['is_healthy']).sum():,} 家"))
    rows += [
        ("　全台健康餐標記", f"{restaurants['is_healthy'].sum():,} 家"),
        ("食藥署營養資料：食材", f"{len(foods):,} 筆，{foods['category'].nunique()} 類"),
    ]
    return html.Section(
        [html.H2("資料檢查（開發用）"),
         html.Table([html.Tr([html.Td(label), html.Td(value)]) for label, value in rows], className="data-table")],
        className="card",
    )
