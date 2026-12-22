"""「這一餐」的草稿（F3、F4）：Choice → 篩選便當菜色／其它 → 調整攝取狀況 → 紀錄完成 共用。

草稿存在瀏覽器的 dcc.Store(id="meal-draft", storage_type="session")，換頁不會遺失，格式：
  {"route": "bento" | "other", "restaurant_id": "KH001" | None, "meal": "午餐" | None,
   "items": [{"key": "i3", "kind": "dish" | "food", "id": "D01", "group": "飯麵",
              "slot": "main_base" | "main_top" | "side1" | "side2" | "side3" | "soup" | None,
              "portion": 1.0, "overrides": {}}]}
本模組只有純函式（輸入草稿、回傳新草稿），方便測試。
"""

import copy

from .data.dishes import GROUPS, food_group, get_dish, item_info
from .data.foods import get_food
from .nutrition import NUTRIENT_RULES

NUTRIENT_KEYS = list(NUTRIENT_RULES)
SIDE_SLOTS = ["side1", "side2", "side3"]
MAX_PORTION = 3.0     # 每道菜最多 3 份（便當盒拖曳、−／＋、拉桿共用）
SLOT_LIMITS = {"main_base": 2, "main_top": 2, "side1": 1, "side2": 1, "side3": 1, "soup": 1}
# 自由拖曳便當盒的預設初始位置（中心點佔便當盒的百分比 x%, y%）；放進去後使用者可任意拖曳
DEFAULT_POSITIONS = {
    "main_base": [(30.0, 50.0), (30.0, 50.0)],
    "main_top": [(30.0, 48.0), (34.0, 56.0)],
    "side1": [(77.5, 19.0)],
    "side2": [(77.5, 50.0)],
    "side3": [(77.5, 81.0)],
}
TAB_LIMIT_MESSAGES = {
    "主食": "主食最多放 2 種",
    "主菜": "主菜最多放 2 種",
    "配菜": "配菜放不下更多了",
    "湯品": "湯品只能放 1 種",
}


def _default_xy(draft: dict, slot: str | None) -> tuple[float, float]:
    """依分類回傳初始中心座標 (x%, y%)；超過預設格數時略微錯開方便拖曳。"""
    if slot in DEFAULT_POSITIONS:
        positions = DEFAULT_POSITIONS[slot]
        idx = _slot_count(draft, slot)
        return positions[min(idx, len(positions) - 1)]
    # 自由放入的額外配菜：錯開放在中央偏右
    extra_idx = sum(1 for item in draft["items"] if item.get("slot") != "soup")
    return (55.0 + (extra_idx % 3) * 6.0, 32.0 + (extra_idx % 3) * 16.0)


def _layer_of(group: str, tab: str | None, slot: str | None) -> str:
    """圖層角色：決定預設大小與上下層疊順序（主食在底、配菜在中、主菜在飯上、湯在湯碗）。"""
    if slot == "soup" or tab == "湯品" or group == "湯":
        return "soup"
    if slot == "main_base" or tab == "主食" or group == "飯麵":
        return "main_base"
    if slot == "main_top" or tab == "主菜" or (tab is None and group in {"肉", "魚"}):
        return "main_top"
    return "side"


def new_draft(route: str = "bento", restaurant_id: str | None = None) -> dict:
    return {"route": route, "restaurant_id": restaurant_id, "meal": None, "items": [], "next": 1}


def ensure(draft: dict | None, route: str | None = None) -> dict:
    """取得可用的草稿；沒有草稿或路線不同時建立新的。"""
    if not draft or (route and draft.get("route") != route and not draft.get("items")):
        return new_draft(route or "bento", (draft or {}).get("restaurant_id"))
    return draft


def _slot_count(draft: dict, slot: str) -> int:
    return sum(1 for item in draft["items"] if item.get("slot") == slot)


def free_slot(draft: dict, group: str, tab: str | None = None) -> str | None:
    """依分類找便當盒裡的空位：主食 → 大格、主菜 → 疊在主食上、配菜 → 空的小格、湯品 → 湯碗。"""
    if tab == "主食" or (tab is None and group == "飯麵"):
        candidates = ["main_base"]
    elif tab == "主菜" or (tab is None and group in {"肉", "魚"}):
        candidates = ["main_top"] if tab == "主菜" else ["main_top"] + SIDE_SLOTS
    elif tab == "湯品" or (tab is None and group == "湯"):
        candidates = ["soup"]
    elif tab == "配菜" or (tab is None and group in {"蔬菜", "水果", "蛋豆"}):
        candidates = SIDE_SLOTS
    else:
        return None
    return next((slot for slot in candidates if _slot_count(draft, slot) < SLOT_LIMITS[slot]), None)


def has_item(draft: dict, kind: str, item_id: str) -> bool:
    return any(item["kind"] == kind and item["id"] == item_id for item in draft["items"])


def add_item(draft: dict, kind: str, item_id: str, *, group: str | None = None, tab: str | None = None,
             require_slot: bool = False) -> tuple[dict, str | None]:
    """加入一樣菜或食材，回傳 (新草稿, 錯誤訊息)。

    require_slot=True（便當頁）：便當盒沒有空位就不加入；
    否則（調整攝取狀況頁）沒有空位仍會加入，只是不畫在便當盒裡。
    """
    draft = copy.deepcopy(draft)
    if has_item(draft, kind, item_id):
        return draft, "已經加入過了"
    if kind == "dish":
        dish = get_dish(item_id)
        if dish is None:
            return draft, "找不到這道菜"
        group = group or dish["group"]
        tab = tab or (dish["tab"] if dish["source"] == "bento" else None)
    else:
        food = get_food(item_id)
        if food is None:
            return draft, "找不到這項食材"
        group = group or food_group(food)
    slot = free_slot(draft, group, tab) if draft.get("route") == "bento" else None
    layer = _layer_of(group, tab, slot)
    if require_slot and layer == "soup" and slot is None:
        return draft, TAB_LIMIT_MESSAGES["湯品"]
    x, y = _default_xy(draft, slot)
    key = f"i{draft.get('next', len(draft['items']) + 1)}"
    draft["next"] = draft.get("next", len(draft["items"]) + 1) + 1
    draft["items"].append({"key": key, "kind": kind, "id": item_id, "group": group, "slot": slot or layer,
                           "layer": layer, "x": x, "y": y, "portion": 1.0, "overrides": {}})
    return draft, None


def set_position(draft: dict, key: str, x: float, y: float) -> dict:
    """更新便當盒內菜色的自由擺放座標（中心點 %）。"""
    draft = copy.deepcopy(draft)
    for item in draft["items"]:
        if item["key"] == key:
            item["x"] = round(max(6.0, min(float(x), 94.0)), 1)
            item["y"] = round(max(8.0, min(float(y), 92.0)), 1)
    return draft


def remove_item(draft: dict, key: str) -> dict:
    draft = copy.deepcopy(draft)
    draft["items"] = [item for item in draft["items"] if item["key"] != key]
    return draft


def set_portion(draft: dict, key: str, portion: float) -> dict:
    draft = copy.deepcopy(draft)
    for item in draft["items"]:
        if item["key"] == key:
            item["portion"] = round(max(0.0, min(float(portion), MAX_PORTION)), 2)
    return draft


def set_overrides(draft: dict, key: str, overrides: dict) -> dict:
    draft = copy.deepcopy(draft)
    for item in draft["items"]:
        if item["key"] == key:
            item["overrides"] = {k: v for k, v in overrides.items() if v != 1}
    return draft


def get_item(draft: dict, key: str) -> dict | None:
    return next((item for item in (draft or {}).get("items", []) if item["key"] == key), None)


def grouped(draft: dict) -> dict[str, list[dict]]:
    """依分區整理：{分區代碼: [項目＋item_info]}，分區順序同 GROUPS。"""
    sections = {group: [] for group in GROUPS}
    for item in draft.get("items", []):
        info = item_info(item)
        if info:
            sections.setdefault(item["group"], []).append({**item, **info})
    return sections


def totals(draft: dict) -> dict:
    result = {key: 0.0 for key in NUTRIENT_KEYS}
    for item in draft.get("items", []):
        info = item_info(item)
        if info:
            for key in NUTRIENT_KEYS:
                result[key] += info["nutrients"][key]
    return {key: round(value, 1) for key, value in result.items()}


def counted_items(draft: dict) -> list[dict]:
    """份數大於 0 的項目（拉到 0 代表沒吃，不計入）。"""
    return [item for item in draft.get("items", []) if float(item.get("portion", 0)) > 0]


def bento_layout(draft: dict) -> dict:
    """便當盒內自由擺放的菜色清單與湯品（只用來畫圖，不影響計算）。

    回傳 {"box": [便當盒內項目], "soup": [湯碗項目], "extra": 0}。
    每個便當盒內項目皆帶有中心座標 (x%, y%) 與圖層 layer（main_base / side / main_top）。
    """
    box_items, soup_items = [], []
    for item in draft.get("items", []):
        info = item_info(item)
        if not info:
            continue
        slot = item.get("slot")
        layer = item.get("layer") or _layer_of(item.get("group", ""), None, slot)
        unit_kcal = item_info({**item, "portion": 1})["nutrients"]["kcal"]   # 1 單位的熱量（拖曳時即時換算用）
        entry = {**item, **info, "layer": layer, "unit_kcal": unit_kcal}
        if layer == "soup":
            soup_items.append(entry)
        else:
            if "x" not in entry or "y" not in entry:
                dx, dy = DEFAULT_POSITIONS.get(slot, [(50.0, 50.0)])[0]
                entry["x"], entry["y"] = dx, dy
            box_items.append(entry)
    return {"box": box_items, "soup": soup_items, "extra": 0}
