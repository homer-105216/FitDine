"""F4 AI 圖像辨識。

本期先完成頁面，不串接外部 API：recognize_meal() 回傳一組固定的示範結果，
讓「辨識結果 → 修改 → 確認儲存」流程可以完整展示。
之後要接上視覺語言模型 API 時只需要改這個函式：
  - 金鑰從環境變數 FITDINE_AI_API_KEY 讀取，不寫進程式、不進 git
  - 把照片縮到長邊 1,024 px、連同菜色清單送出，要求模型只回傳下方格式的 JSON
  - 設 20 秒逾時；失敗或回傳不是 JSON 時丟出例外，頁面會請使用者改用便當盒或手動輸入
"""

import os

DEMO_RESULT = {
    "is_bento": True,
    "items": [
        {"name": "白飯", "dish_id": "D01", "slot": "main_base", "portion": 1.0, "confidence": 0.92},
        {"name": "滷排骨", "dish_id": "D11", "slot": "main_top", "portion": 1.0, "confidence": 0.81},
        {"name": "炒高麗菜", "dish_id": "D21", "slot": "side1", "portion": 1.0, "confidence": 0.74},
        {"name": "滷蛋", "dish_id": "D28", "slot": "side2", "portion": 1.0, "confidence": 0.55},
    ],
}
LOW_CONFIDENCE = 0.6


def api_configured() -> bool:
    return bool(os.environ.get("FITDINE_AI_API_KEY"))


def recognize_meal(image_bytes: bytes | None = None, dishes: list[dict] | None = None) -> dict:
    """回傳 {"is_bento": bool, "items": [{name, dish_id, slot, portion, confidence}], "demo": bool}。"""
    return {**DEMO_RESULT, "demo": True}
