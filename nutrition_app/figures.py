"""Plotly 圖表。"""

import plotly.graph_objects as go

# 雷達上各類別的顏色（與清單的類別標籤同色）
CATEGORY_COLORS = {
    "健康餐盒": "#34d399",
    "素食": "#a3e635",
    "蔬食": "#38bdf8",
    "沙拉／波奇／果昔": "#f472b6",
    "輕食": "#c084fc",
}
CLOSING_COLOR = "#f59e0b"
GRID_COLOR = "rgba(167, 243, 208, .28)"
LABEL_COLOR = "rgba(209, 250, 229, .85)"


def _ring_label(meters: float) -> str:
    return f"{meters:,.0f} m" if meters < 1000 else f"{meters / 1000:g} km"


def radar_figure(frame, radius_m: float, revision: str = "radar") -> go.Figure:
    """健康餐雷達（F1）：圓心為使用者，角度為方位（正北朝上、順時針），半徑為距離。

    frame 需含 id、name、category、distance_m、bearing_deg、status、rank（排序後的名次）。
    點擊店家點會觸發 clickData，customdata[0] 為店家 id。
    """
    figure = go.Figure()
    if len(frame):
        closing = frame[frame["status"] == "closing"]
        if len(closing):
            # 即將休息：外圈橘色光暈
            figure.add_trace(go.Scatterpolar(
                r=closing["distance_m"], theta=closing["bearing_deg"], mode="markers",
                marker={"size": 30, "color": CLOSING_COLOR, "opacity": .35},
                hoverinfo="skip", showlegend=False,
            ))
        for category, color in CATEGORY_COLORS.items():
            group = frame[frame["category"] == category]
            if not len(group):
                continue
            labels = [str(rank) if rank <= 3 else "" for rank in group["rank"]]
            figure.add_trace(go.Scatterpolar(
                r=group["distance_m"], theta=group["bearing_deg"], mode="markers+text",
                text=labels, textposition="middle center",
                textfont={"color": "#0b231a", "size": 11, "family": "Inter, sans-serif"},
                marker={"size": [20 if rank <= 3 else 14 for rank in group["rank"]], "color": color,
                        "line": {"width": [3 if s == "closing" else 1.5 for s in group["status"]],
                                 "color": [CLOSING_COLOR if s == "closing" else "#0b231a" for s in group["status"]]}},
                customdata=list(zip(group["id"], group["name"], group["distance_m"].round())),
                hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]:,.0f} m<extra></extra>",
                name=category, showlegend=False,
            ))
    # 使用者位置（圓心）
    figure.add_trace(go.Scatterpolar(
        r=[0], theta=[0], mode="markers", marker={"size": 16, "color": "#ffffff", "line": {"width": 4, "color": "#2563eb"}},
        hovertemplate="你的位置<extra></extra>", showlegend=False,
    ))
    rings = [radius_m * step / 4 for step in (1, 2, 3, 4)]
    figure.update_layout(
        polar={
            "bgcolor": "rgba(0,0,0,0)",
            "radialaxis": {"range": [0, radius_m * 1.04], "tickvals": rings, "ticktext": [_ring_label(r) for r in rings],
                           "angle": 90, "tickangle": 90, "gridcolor": GRID_COLOR, "linecolor": "rgba(0,0,0,0)",
                           "tickfont": {"color": LABEL_COLOR, "size": 10}, "showline": False},
            "angularaxis": {"rotation": 90, "direction": "clockwise", "tickvals": [0, 90, 180, 270],
                            "ticktext": ["北", "東", "南", "西"], "gridcolor": GRID_COLOR, "linecolor": GRID_COLOR,
                            "tickfont": {"color": LABEL_COLOR, "size": 12}},
        },
        paper_bgcolor="rgba(0,0,0,0)",
        margin={"l": 28, "r": 28, "t": 24, "b": 24},
        uirevision=revision,
        clickmode="event",
        hoverlabel={"bgcolor": "white", "font_size": 13},
        dragmode=False,
    )
    return figure
