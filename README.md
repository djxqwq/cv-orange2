# cv-orange

CV 检测 FastAPI 后端服务，当前包含：

- **脐橙树冠**：YOLO OBB + SAM，同步返回投影面积相关结构化结果
- **脐橙沙皮**：YOLO 分割 + OBB 病斑检测，同步返回占比与标注图 URL

> **服务器部署？** 查看 [部署文档（虚拟环境版）](DEPLOY.md)  
> **完整代码结构 + 接口字段？** 查看 [项目说明](项目说明.md)

## 环境要求

- Python 3.11+（<3.14）
- Poetry（依赖与虚拟环境统一管理）

## 快速开始

### 1. 安装 Poetry

```bash
# 推荐用 pipx 隔离安装
pipx install poetry

# 或直接 pip
pip install poetry
```

### 2. 安装依赖

项目已通过 `poetry.toml` 配置 `in-project = true`，Poetry 会在项目根目录自动创建并复用 `.venv/` 虚拟环境，**无需手动 `python -m venv`**。`pyproject.toml` 已配置阿里云镜像源，安装直接走镜像加速：

```bash
poetry install
```

安装完成后所有命令通过 `poetry run` 在 `.venv/` 中执行，无需手动 `source .venv/bin/activate`（如希望直接用 `python` / `pytest`，可手动 activate 或用 `poetry shell`）。

### 3. 放置模型文件

将模型文件放入 `app/models/`（或配置文件中指定的路径）：

**脐橙树冠**
- `best.pt` — YOLO OBB 树冠检测模型
- `sam_vit_h_4b8939.pth` — SAM 分割模型（vit_h 版本）

**脐橙沙皮**
- `yolo11n-seg.pt` — 橙子分割模型
- `orange-obb.pt` — 沙皮/病斑 OBB 检测模型

### 4. 配置环境变量

项目通过 `APP_ENV` 环境变量区分三套配置，对应三个配置文件：

| APP_ENV 值 | 配置文件 | 适用场景 |
|------------|----------|----------|
| `local`（默认） | `.env.local.yaml` | 本地开发，DEBUG=true，HOST=127.0.0.1 |
| `test` | `.env.test.yaml` | 测试环境，DEBUG=false，HOST=0.0.0.0 |
| `prod` | `.env.prod.yaml` | 生产环境，DEBUG=false，CORS 限定域名，MAX_IMAGE_SIDE=4096 |

编辑对应环境的配置文件，确认模型路径与实际文件一致（默认值为 `app/models/best.pt` 和 `app/models/sam_vit_h_4b8939.pth`）。

### 5. 启动服务

```bash
# 本地开发（默认加载 .env.local.yaml）
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 指定测试环境
APP_ENV=test poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000

# 指定生产环境
APP_ENV=prod poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

启动后访问 http://localhost:8000/docs 查看 Swagger 在线 API 文档。

## 环境切换

通过设置 `APP_ENV` 环境变量即可切换运行环境：

```bash
# 方式一：启动时指定
APP_ENV=test poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000

# 方式二：导出为当前 Shell 环境变量
export APP_ENV=prod
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000

# 方式三：写入系统环境变量（永久生效）
echo 'export APP_ENV=prod' >> ~/.bashrc
source ~/.bashrc
```

不设置 `APP_ENV` 时默认使用 `local` 环境，加载 `.env.local.yaml`。

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/v1/health` | 健康检查 |
| `POST` | `/api/v1/detect/tree` | 脐橙树冠：提交图片链接，同步返回识别结果 |
| `POST` | `/api/v1/detect/orange` | 脐橙沙皮：对齐原 jasmine 返回（boxImageUrl/fillImageUrl/ratio） |

### POST /api/v1/detect/tree

**请求体**：

```json
{
  "urls": [
    "https://example.com/image1.jpg",
    "https://example.com/image2.jpg"
  ]
}
```

**响应示例**：

```json
{
  "results": [
    {
      "image_id": "tmp1ey566v6.jpg",
      "width": 5472,
      "height": 3648,
      "objects": [
        {
          "id": 1,
          "class_name": "tree_crown",
          "confidence": 0.93,
          "obb": [[120, 85], [180, 92], [175, 130], [115, 123]],
          "polygon": [[120, 80], [135, 75], [180, 90], [195, 130], [170, 165], [130, 160], [115, 120], [120, 80]],
          "mask_area": 12345
        }
      ],
      "error": null
    }
  ]
}
```

### 响应字段说明

**单图层级（results 内单个元素）**

| 字段 | 类型 | 说明 |
|------|------|------|
| `image_id` | string | 图片临时唯一标识 ID |
| `width` | int | 原图原始像素宽度 |
| `height` | int | 原图原始像素高度 |
| `objects` | array | 检测分割出的树冠目标数组 |
| `error` | string/null | 错误信息，无错误时为 `null` |

**单棵树冠层级（objects 内单个元素）**

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | int | 树冠编号，从 1 开始递增 |
| `class_name` | string | 目标类别名称（固定为 `tree_crown`） |
| `confidence` | float | 置信度（0~1，越接近 1 越准确） |
| `obb` | array | 旋转包围盒，4 个顶点坐标 `[[x,y],...]` |
| `polygon` | array | 树冠分割轮廓多边形，连续像素坐标点数组，首尾闭合 |
| `mask_area` | int | 树冠分割区域像素总面积 |

### 坐标基准说明

polygon 和 obb 坐标基于缩放后的小图（最长边 1024px），前端需根据 `width/height` 按比例还原到原图：

```javascript
const scaleX = displayW / apiW;
const scaleY = displayH / apiH;
point[0] *= scaleX;
point[1] *= scaleY;
```

### 异常处理

| 场景 | 返回 |
|------|------|
| 图片链接无法访问 | `error: "图片下载失败"` |
| 图片内无树冠 | `objects: []`，`error: null` |
| 服务内部错误 | HTTP 500 |

### POST /api/v1/detect/orange

对齐原 jasmine 返回结构（原接口为 GET，现统一为 POST）。

**请求体**：

```json
{
  "image_url": "https://example.com/image1.jpg"
}
```

**响应示例**：

```json
{
  "success": true,
  "code": 200,
  "message": "成功",
  "data": {
    "boxImageUrl": "http://host:8000/orange_img/xxx_box.jpg",
    "fillImageUrl": "http://host:8000/orange_img/xxx_orange_fill.jpg",
    "ratio": 12.5
  }
}
```

标注图只保存在项目本地 `orange_img/upload/`；若 **M-FILE** 可用则同时上传文件中心。返回值优先使用文件中心 `fileUrl`，上传失败则返回本机 `/orange_img/` 地址。

依赖：`APOLLO_URL`（读 Eureka 地址）+ 启动时注册 Eureka + 网络可达 `M-FILE`。

## 配置说明

所有配置项在三个环境配置文件中统一管理（`.env.local.yaml` / `.env.test.yaml` / `.env.prod.yaml`）：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `APP_ENV` | local | 当前环境（local / test / prod） |
| `HOST` | 0.0.0.0 | 监听地址 |
| `PORT` | 8000 | 监听端口 |
| `YOLO_MODEL_PATH` | app/models/best.pt | 树冠 YOLO 模型路径 |
| `SAM_CHECKPOINT_PATH` | app/models/sam_vit_h_4b8939.pth | SAM 模型路径 |
| `ORANGE_SEG_MODEL_PATH` | （空） | 沙皮分割模型路径 |
| `ORANGE_OBB_MODEL_PATH` | （空） | 沙皮 OBB 模型路径 |
| `DEFAULT_CONF` | 0.5 | 树冠默认置信度阈值 |
| `DEFAULT_IOU` | 0.5 | 树冠默认 IOU 阈值 |
| `PEEL_SEG_CONF` | 0.1 | 沙皮分割置信度 |
| `PEEL_OBB_CONF` | 0.45 | 沙皮 OBB 置信度 |
| `PEEL_OBB_IOU` | 0.3 | 沙皮 OBB IOU |
| `PEEL_TARGET_CLASS_ID` | 49 | 分割目标类别 ID（橙子） |
| `MAX_IMAGE_SIDE` | 2048 | 图片最大边长（树冠） |
| `CORS_ORIGINS` | ["*"] | 跨域白名单 |

未配置任何字段时服务也可正常启动，程序自动使用上述内置默认值。

## 架构设计

接口采用**清晰的分层架构**，职责分明，不存在杂糅：

```
请求 → API 层 (endpoints/) → 服务层 (services/) → 算法层 (services/) → 返回结果
```

### 分层说明

| 层级 | 文件 | 职责 |
|------|------|------|
| **API 层** | `endpoints/detection.py` / `endpoints/peel.py` | 接收请求、参数校验、组装 Pydantic 响应 |
| **服务层** | `services/detection.py` / `services/peel.py` | 下载图片、管理模型生命周期、调度检测 |
| **算法层** | `services/segment_sam_obb.py` / `services/peel_detect.py` | 树冠 YOLO+SAM / 沙皮 seg+OBB |

每层只依赖下一层，不跨层调用，便于维护和测试。

### 设计优点

1. **独立模型生命周期** — 树冠模型维持原有懒加载缓存；沙皮分割和 OBB 模型每次请求重新加载并在完成后释放
2. **结构化数据返回** — 返回完整的树冠信息：OBB 包围盒（4 顶点）、多边形轮廓（首尾闭合）、像素面积
3. **错误隔离** — 每张图片独立处理，单张失败不影响其他图片，错误信息记录在 `error` 字段
4. **配置灵活** — 使用 `pydantic-settings`，支持多环境配置文件切换，自动类型转换和校验
5. **批量处理** — 一次请求可提交多张图片链接，服务端依次下载并检测
6. **Pydantic 数据模型** — 自动参数校验、类型转换、Swagger 文档生成

## 目录结构

```
cv-orange/
├── app/                          # FastAPI 应用
│   ├── main.py                   # 应用入口
│   ├── api/v1/
│   │   ├── router.py             # 路由汇总
│   │   └── endpoints/
│   │       ├── detection.py      # 树冠识别接口
│   │       ├── peel.py           # 沙皮识别接口
│   │       └── health.py         # 健康检查
│   ├── core/
│   │   └── config.py             # 全局配置（根据 APP_ENV 加载对应配置文件）
│   ├── models/                   # 模型文件
│   │   ├── best.pt               # YOLO OBB 树冠模型
│   │   ├── sam_vit_h_4b8939.pth  # SAM 分割模型
│   │   ├── yolo11n-seg.pt        # 沙皮分割模型
│   │   └── orange-obb.pt         # 沙皮 OBB 模型
│   ├── schemas/
│   │   ├── detection.py          # 树冠请求/响应模型
│   │   └── peel.py               # 沙皮请求/响应模型
│   └── services/
│       ├── detection.py          # 树冠业务逻辑
│       ├── segment_sam_obb.py    # YOLO OBB + SAM 分割算法
│       ├── peel.py               # 沙皮业务逻辑
│       ├── peel_detect.py        # 沙皮分割 + OBB 算法
│       └── verify_segmentation_multi.py
├── tests/
│   ├── test_main.py
│   └── test_peel.py
├── .env.local.yaml               # 本地环境配置
├── .env.test.yaml                # 测试环境配置
├── .env.prod.yaml                # 生产环境配置
├── pyproject.toml                # Poetry 依赖管理
├── poetry.toml                   # Poetry 本地配置（in-project=true，.venv 建于项目内）
└── README.md
```
