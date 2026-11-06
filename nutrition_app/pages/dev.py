"""開發用資料檢查頁（/dev/data）：確認各資料集都能正確載入，並列出筆數。"""

from dash import html

from ..config import TARGET_CITIES
from ..data import load_foods, load_places, load_restaurants


def render(page, params, ctx):
    foods = load_foods()
    places = load_places()
    restaurants, update_time = load_restaurants()

    rows = [("食藥署食品營養成分：食材", f"{len(foods):,} 筆，{foods['category'].nunique()} 類")]
    for kind, label in (("box", "健康餐盒（自行整理）"), ("bureau", "衛生局輔導健康餐飲店")):
        group = places[places["kind"] == kind] if len(places) else places
        rows.append((label, f"{len(group):,} 家，有座標 {int(group['has_geo'].sum()) if len(group) else 0:,} 家"))
    rows.append(("觀光資訊資料庫（僅評估，未用於地圖）", f"{len(restaurants):,} 家（更新 {update_time}）"))
    for city in TARGET_CITIES:
        in_city = restaurants["city"] == city
        rows.append((f"　{city}", f"{in_city.sum():,} 家，關鍵字標記健康餐 {(in_city & restaurants['is_healthy']).sum():,} 家"))

    return html.Section(
        [html.H2("資料檢查（開發用）"),
         html.Table([html.Tr([html.Td(label), html.Td(value)]) for label, value in rows], className="data-table")],
        className="card",
    )
