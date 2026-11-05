"""資料存取層：各頁面透過這裡取得整理好的 DataFrame。

資料只在第一次呼叫時讀取，之後使用快取，避免每個回呼重複讀檔。
"""

from .foods import food_categories, get_food, load_foods, search_foods
from .places import format_distance, get_place, load_places, menu_for, query_places
from .restaurants import load_restaurants

__all__ = ["food_categories", "get_food", "load_foods", "search_foods", "load_restaurants",
           "format_distance", "get_place", "load_places", "menu_for", "query_places"]
