"""資料存取層：各頁面透過這裡取得整理好的資料。

資料只在第一次呼叫時讀取，之後使用快取（CSV 檔案修改後會自動重新讀取）。
"""

from .foods import food_categories, get_food, load_foods, search_foods
from .restaurants import get_restaurant, load_restaurants, nearby_open

__all__ = ["food_categories", "get_food", "load_foods", "search_foods",
           "get_restaurant", "load_restaurants", "nearby_open"]
