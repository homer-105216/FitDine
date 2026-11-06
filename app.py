"""FitDine 的啟動入口。

執行 python app.py 啟動；部署時可使用 app:server。
"""

from nutrition_app import create_app

app = create_app()
server = app.server


if __name__ == "__main__":
    app.run(debug=True)
