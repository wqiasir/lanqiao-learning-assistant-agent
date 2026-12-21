# FastAPI 学习资料

FastAPI 是基于 Python 类型提示构建 Web API 的框架。
项目使用 Uvicorn 启动开发服务，常见命令为 `uvicorn app.main:app --reload`。

服务启动后，可以访问 `/docs` 查看自动生成的 Swagger 接口文档。
Pydantic 模型负责请求体和响应数据的校验，校验失败时框架返回参数错误。
