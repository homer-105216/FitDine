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
SLOT_LIMITS = {"main_base": 2, "main_top": 2, "side1": 1, "side2": 1, "side3": 1, "soup": 1}
TAB_LIMIT_MESSAGES = {
    "主食": "主食最多放 2 種",
    "主菜": "主菜最多放 2 種",
    "配菜": "三個配菜格都滿了，請先移除一樣",
    "湯品": "湯品只能放 1 種",
}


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
    elif tab == "配菜" or (tab is None and group in {"蔬菜", "水果"}):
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
    if require_slot and slot is None:
        return draft, TAB_LIMIT_MESSAGES.get(tab, "便當盒已經放滿了")
    key = f"i{draft.get('next', len(draft['items']) + 1)}"
    draft["next"] = draft.get("next", len(draft["items"]) + 1) + 1
    draft["items"].append({"key": key, "kind": kind, "id": item_id, "group": group, "slot": slot,
                           "portion": 1.0, "overrides": {}})
    return draft, None


def remove_item(draft: dict, key: str) -> dict:
    draft = copy.deepcopy(draft)
    draft["items"] = [item for item in draft["items"] if item["key"] != key]
    return draft


def set_portion(draft: dict, key: str, portion: float) -> dict:
    draft = copy.deepcopy(draft)
    for item in draft["items"]:
        if item["key"] == key:
            item["portion"] = max(0.0, min(float(portion), 1.5))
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
    """便當盒每一格放了什麼與填滿程度（只用來畫圖，不影響計算）。

    回傳 {slot: [{"name", "icon", "fill"}]}，另有 "extra": 沒有位置的項目數。
    大格以 1.5 碗飯為滿、小格以 1.5 碟為滿、湯碗以 1 碗為滿。
    """
    capacity = {"main_base": 300, "main_top": 300, "side1": 150, "side2": 150, "side3": 150, "soup": 250}
    layout = {slot: [] for slot in capacity}
    extra = 0
    for item in draft.get("items", []):
        info = item_info(item)
        if not info:
            continue
        slot = item.get("slot")
        if slot not in layout:
            extra += 1
            continue
        layout[slot].append({"key": item["key"], "name": info["name"], "icon": info["icon"],
                             "fill": min(info["grams"] / capacity[slot], 1.0)})
    layout["extra"] = extra
    return layout
