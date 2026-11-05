"""Plotly 圖表。"""

import plotly.graph_objects as go

ACCENT = "#16a07a"
USER_COLOR = "#2563eb"
KIND_STYLES = {
    "box": ("健康餐盒", ACCENT),
    "bureau": ("衛生局輔導", "#f59e0b"),
}


def store_map(frame, center: tuple[float, float], zoom: float, location: dict | None = None,
              revision: str = "map") -> go.Figure:
    """健康餐店家地圖（Wireflow 6）。

    使用 OpenStreetMap 圖磚，不需要 API 金鑰。健康餐盒為綠色、衛生局輔導為橘色。
    點擊店家標記會觸發 clickData，
    customdata[0] 為店家 id，由回呼導向店家詳細頁。
    """
    figure = go.Figure()
    points = frame[frame["has_geo"]] if len(frame) else frame
    for kind, (label, color) in KIND_STYLES.items():
        group = points[points["kind"] == kind] if len(points) else points
        if not len(group):
            continue
        figure.add_trace(go.Scattermap(
            lat=group["lat"], lon=group["lon"], mode="markers",
            marker={"size": 15 if kind == "box" else 12, "color": color},
            customdata=list(zip(group["id"], group["district"], group["hours"].replace("", label))),
            text=group["name"],
            hovertemplate="<b>%{text}</b><br>%{customdata[1]}・%{customdata[2]}<extra></extra>",
            name=label,
        ))
    if location and location.get("lat") is not None:
        figure.add_trace(go.Scattermap(
            lat=[location["lat"]], lon=[location["lon"]], mode="markers",
            marker={"size": 16, "color": USER_COLOR}, hovertemplate="你的位置<extra></extra>", name="你的位置",
        ))
    figure.update_layout(
        map={"style": "open-street-map", "center": {"lat": center[0], "lon": center[1]}, "zoom": zoom},
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        showlegend=False,
        uirevision=revision,   # 同一個 revision 下保留使用者自己縮放、拖曳的位置
        clickmode="event",
        hoverlabel={"bgcolor": "white", "font_size": 13},
    )
    return figure
