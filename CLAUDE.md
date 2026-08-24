# cv-orange 项目规则

## 项目定位
基于 FastAPI 的后端服务（项目名 cv-orange，推测与 CV/图像相关，待确认业务方向）。

## 技术栈
- Python 3.11+
- FastAPI + Uvicorn
- Pydantic v2 / pydantic-settings
- 依赖管理：Poetry
- 包管理器与运行入口统一用 Poetry，不混用 pip + requirements.txt

## 目录结构约定
```
cv-orange/
├── app/
│   ├── main.py              # FastAPI 应用入口（create_app）
│   ├── api/                 # 路由层（按版本划分 v1/）
│   │   └── v1/
│   │       ├── router.py    # 聚合 v1 路由
│   │       └── endpoints/   # 具体业务路由模块
│   ├── core/                # 全局基础设施
│   │   ├── config.py        # Settings（pydantic-settings）
│   │   └── logging.py       # 日志配置
│   ├── schemas/             # Pydantic 请求/响应模型
│   ├── services/            # 业务逻辑层（路由不直接写业务）
│   ├── models/              # ORM / 领域模型
│   ├── db/                  # 数据库连接、Session
│   └── deps.py              # FastAPI Depends 依赖
├── tests/                   # pytest 测试（镜像 app/ 结构）
├── .env.example             # 环境变量样例（提交）
├── .env                     # 本地真实配置（不提交）
├── pyproject.toml           # Poetry 依赖与项目元数据
├── poetry.lock              # 锁定版本（提交）
└── README.md
```

## 编码规范
- 路由层只做：参数解析 → 调 service → 返回。**业务逻辑放 service 层**
- 所有外部入参用 Pydantic schema 校验，不直接接 dict
- 配置统一从 `app.core.config.settings` 读，**不**在业务代码里 `os.getenv`
- 异常处理：业务异常用自定义异常类 + 全局 handler，不在路由里 try/except 一片
- 类型注解：函数签名必须带类型；不要用 `Any` 糊弄
- 不写无意义注释；写 Why，不写 What

## 命名
- 文件/模块：`snake_case`
- 类：`PascalCase`
- 路由前缀：`/api/v1/<resource>`，资源名用复数名词

## 环境与命令
所有 Python 命令走 poetry，不直接用 python/pip：
- 安装依赖：`poetry install`
- 添加依赖：`poetry add <pkg>`；开发依赖：`poetry add --group dev <pkg>`
- 运行服务：`poetry run uvicorn app.main:app --reload --port 8000 --timeout-keep-alive 120`
- 跑测试：`poetry run pytest`
- 格式化：`poetry run ruff format .`
- 静态检查：`poetry run ruff check .`

## Git 约定
- 不提交：`.env`、`__pycache__/`、`.venv/`、`.idea/`、`*.pyc`
- 提交：`.env.example`、`poetry.lock`

## 业务域（待补）
- 核心实体 / 业务边界：TODO
- 接口文档：跑起来后访问 `/docs`
