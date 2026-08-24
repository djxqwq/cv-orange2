# 修改完成完整版 cv-orange 部署文档（修复所有实测踩坑问题）
> **项目介绍 / API 文档？** 查看 [README](README.md)

## 一、项目概述
脐橙树冠投影面积检测 FastAPI 后端服务，基于 YOLO OBB + SAM 分割模型，同步返回识别结果。采用虚拟环境隔离部署，全部环境依赖局限在项目目录内，不污染系统全局环境。

## 二、环境要求
- 操作系统：CentOS 7+ / Ubuntu 18.04+
- 架构：x86_64
- Python **3.11 / 3.12 / 3.13**（`pyproject.toml` 要求 `>=3.11,<3.14`，不要用 3.10 / 3.14）
- GPU：支持 CUDA（推荐，SAM 模型 CPU 运行极慢）
- 磁盘空间：≥ 10GB（模型文件 + 环境依赖）

## 三、文件准备
上传以下文件到服务器：
1. 项目代码（`app/`、`tests/` 等）
2. `pyproject.toml`、`poetry.lock`（依赖声明与锁）
3. `.env.local.yaml` / `.env.test.yaml` / `.env.prod.yaml`（三套环境配置）
4. 模型文件放入项目 `models/`（或 `app/models/`，与 `.env` 路径一致，不要放进 git）：
   - 树冠：`best.pt`（YOLO OBB）、`sam_vit_h_4b8939.pth`（SAM）
   - 沙皮：`yolo11n-seg.pt`（分割）、`orange-obb.pt`（OBB，以磁盘实际文件名为准）

## 四、完整部署步骤
### 4.1 进入项目目录
```bash
cd ~/cv-orange
```

### 4.2 安装 Python 3.11+
如果系统没有可用 Python，使用 conda（Miniforge）安装：
```bash
wget https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh
bash Miniforge3-Linux-x86_64.sh -b -p ./miniforge3
source ./miniforge3/etc/profile.d/conda.sh
conda create -n cv-orange python=3.11 -y
conda activate cv-orange
```
> 服务器已有 `cv-orange` conda 环境（Python 3.11）可直接跳过。

### 4.3 创建/激活虚拟环境
```bash
conda activate cv-orange
# 或：python3.11 -m venv .venv && source .venv/bin/activate
```

### 4.4 安装系统编译依赖
```bash
# CentOS
yum install -y gcc libjpeg-turbo-devel zlib-devel libpng-devel freetype-devel

# Ubuntu
apt-get install -y gcc libjpeg-turbo8-dev zlib1g-dev libpng-dev libfreetype6-dev
```

### 4.5 生成正确的 poetry.lock 并安装依赖（在服务器执行）

**正确做法：在服务器 Linux + Python 3.11 环境生成锁，不要在 Windows 本机强行生成。**

```bash
cd /home/admin/cv-orange
conda activate cv-orange
export CFLAGS="-std=c99"

# Poetry 复用当前 conda，不另建 .venv
pip install poetry
poetry config virtualenvs.create false --local

# 1) 已有可用 torch（如 2.6.0+cu124）就不要重装
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"

# 2) 仅当没有 torch / CUDA 不可用时再装（二选一）
# pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124

# 3) 按当前 pyproject.toml 重新生成锁并安装
poetry lock
poetry install --no-interaction --without dev
```

说明：
- `poetry.lock` 与 `pyproject.toml` 不一致时，会出现 `pyproject.toml changed significantly`，必须先 `poetry lock`。
- 服务器生成的 lock 仅本机使用；**不要把服务器 lock 推回仓库覆盖 Windows 锁**。
- 若环境已就绪、只缺沙皮新依赖，可快速补装：
  ```bash
  pip install py-eureka-client==0.11.9 netifaces==0.11.0
  ```

### 4.6 配置环境变量
| APP_ENV | 配置文件 | 场景 |
|---------|----------|------|
| `local` | `.env.local.yaml` | 本地开发 |
| `test` | `.env.test.yaml` | 测试 |
| `prod` | `.env.prod.yaml` | 生产 |

```bash
vi .env.prod.yaml
ls -lh models/ app/models/   # 先看实际文件名再改路径
```

必改项示例（路径按服务器真实文件改）：
```yaml
YOLO_MODEL_PATH=/home/admin/cv-orange/models/best.pt
SAM_CHECKPOINT_PATH=/home/admin/cv-orange/models/sam_vit_h_4b8939.pth
ORANGE_SEG_MODEL_PATH=/home/admin/cv-orange/models/yolo11n-seg.pt
ORANGE_OBB_MODEL_PATH=/home/admin/cv-orange/models/orange-obb.pt
ORANGE_UPLOAD_PATH=orange_img/upload

# 公司文件中心 M-FILE（经 Eureka 发现服务名 M-FILE）
APOLLO_URL=http://apollo-config-server.yst.com.cn
EUREKA_SERVER_URL=
FILE_CONFIG_CODE=cv-jasmine-inference
FILE_PATH=cv-jasmine-inference
```

说明：
- `FILE_CONFIG_CODE` / `FILE_PATH`：上传公司文件中心的业务编码与路径（见 `app/services/file_center.py`）。
- 若暂时不用 M-FILE，把 `APOLLO_URL` / `EUREKA_SERVER_URL` 留空即可，结果图走本地 `/orange_img/`。

### 4.7 启动服务
前台调试模式（实时看日志，关闭 SSH 即停止）：
```bash
# 默认 local 环境
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000

# 指定生产环境
APP_ENV=prod poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

后台常驻模式（生产部署，断开 SSH 不停止）：
```bash
APP_ENV=prod nohup poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000 > nohup.out 2>&1 &
```
启动后访问 `http://服务器IP:8000/docs` 查看 Swagger 在线 API 文档。

## 五、环境切换
通过设置 `APP_ENV` 环境变量即可切换运行环境，程序会自动加载对应的配置文件：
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

## 六、常用运维命令
### 6.1 查看后台实时日志
```bash
tail -f nohup.out
```

### 6.2 查看 GPU 占用状态
```bash
nvidia-smi
```

### 6.3 停止服务
```bash
# 查看端口占用进程
sudo lsof -i :8000
# 或：sudo netstat -tlnp | grep :8000

# 杀掉进程（替换为实际 PID）
kill -9 <进程号>
```

### 6.4 新开 SSH 终端一键进入环境
```bash
# 如果用的是 conda
cd ~/cv-orange && source ./miniforge3/etc/profile.d/conda.sh && conda activate cv-orange

# 如果用的是 venv
cd ~/cv-orange && source .venv/bin/activate
```

### 6.5 退出虚拟环境
```bash
# conda 环境
conda deactivate

# venv 环境
deactivate
```

### 6.6 校验GPU与算法依赖是否完整（新增）
```bash
# 验证CUDA是否可用、torch是否正常安装
poetry run python -c "import torch; print('CUDA可用:', torch.cuda.is_available(), 'CUDA版本:', torch.version.cuda)"
# 验证算法核心库无缺失
poetry run python -c "import ultralytics, cv2, numpy, segment_anything; print('算法依赖全部导入成功')"
```

## 七、常见问题
### 7.1 Pillow 编译报错
报错特征：
- `for loop initial declarations are only allowed in C99 mode`
- `The headers or library files could not be found for jpeg`

原因：CentOS 7 自带 gcc 4.8.5 默认遵循 C89 标准，不支持 for 循环内定义变量；新版 Pillow 源码使用了 C99 语法，需要指定编译标准。

解决：先执行步骤 4.4 安装系统依赖，再执行步骤 4.5 加 `CFLAGS="-std=c99"` 安装。

### 7.2 模型加载失败 / 路径错误
检查 `.env.prod.yaml` 路径与 `models/` 实际文件名一致：
- `/home/admin/cv-orange/models/best.pt`
- `/home/admin/cv-orange/models/sam_vit_h_4b8939.pth`
- `/home/admin/cv-orange/models/yolo11n-seg.pt`
- `/home/admin/cv-orange/models/orange-obb.pt`

### 7.3 依赖下载超时
`pyproject.toml` 中已配置阿里云镜像源（`mirrors.aliyun.com`）。如果仍然超时，可临时改用清华源：
```bash
# 修改 pyproject.toml，将 mirrors.aliyun.com 替换为 pypi.tuna.tsinghua.edu.cn
vi pyproject.toml
```

### 7.4 环境配置文件未生效
确认 `APP_ENV` 环境变量设置正确，程序会在项目根目录查找 `.env.{APP_ENV}.yaml` 文件。

### 7.5 Linux 部署时 nvidia CUDA 包安装失败（重写修正原错误方案）
#### 报错特征
`cuda-bindings`、`nvidia-cuda-cupti`、`nvidia-cublas`、`nvidia-nccl-cu13`、`nvidia-cusolver` 等包安装失败，提示 `abi tags 不支持`、找不到对应平台轮子文件。

#### 根因
1. `poetry.lock` 在 Windows 本地生成，锁定仅Windows平台可用的cuda系列wheel；Linux x86_64无对应安装包；
2. 该类cuda包是`ultralytics`间接引入的子依赖，项目未手动声明；
3. Poetry会持续抛出警告，但不会终止整体安装流程；
4. Linux环境依靠手动提前安装的torch提供完整CUDA加速，缺失该类pip包不影响模型推理。

#### 正确处理流程
1. 服务器上先确认 torch/CUDA 可用（已有就别重装）；
2. 执行 `poetry lock` 再 `poetry install --without dev`；
3. 忽略 Windows 特有 cuda wheel 警告；服务器 lock 勿推回仓库。

### 7.6 ModuleNotFoundError: No module named 'torch'
根因：开启`virtualenvs.create false`复用conda环境，Poetry不会自动安装torch；
解决：执行4.5中前置pip安装torch命令，再校验cuda可用性。

## 八、目录结构
```
cv-orange/
├── app/                          # FastAPI 应用
│   ├── main.py                   # 应用入口
│   ├── api/v1/
│   │   ├── router.py             # 路由汇总
│   │   └── endpoints/
│   │       ├── detection.py      # 核心识别接口
│   │       └── health.py         # 健康检查
│   ├── core/
│   │   └── config.py             # 全局配置（根据 APP_ENV 加载对应配置文件）
│   ├── models/                   # 模型文件
│   │   ├── best.pt               # YOLO OBB 模型
│   │   └── sam_vit_h_4b8939.pth  # SAM 分割模型
│   ├── schemas/
│   │   └── detection.py          # 请求/响应模型
│   └── services/
│       ├── detection.py          # 业务逻辑
│       ├── segment_sam_obb.py    # YOLO OBB + SAM 分割算法
│       └── verify_segmentation_multi.py
├── tests/
│   └── test_main.py
├── .venv/                        # Python 虚拟环境（安装后生成）
├── miniforge3/                   # Miniforge 环境（如通过 conda 安装，可选）
├── .env.local.yaml               # 本地环境配置
├── .env.test.yaml                # 测试环境配置
├── .env.prod.yaml                # 生产环境配置
├── pyproject.toml                # Poetry 依赖管理
├── poetry.toml                   # Poetry 本地配置
└── README.md
```

## 九、架构设计
### 9.1 三层架构图
```
请求 → API 层 (endpoints/) → 服务层 (services/) → 算法层 (services/) → 返回结果
```

### 9.2 各层职责说明
| 层级 | 文件 | 职责 |
|------|------|------|
| API 层 | `endpoints/detection.py` | 接收请求、参数校验、组装响应、路由分发 |
| 服务层 | `services/detection.py` | 图片下载、模型懒加载与缓存、调度检测、错误隔离 |
| 算法层 | `services/segment_sam_obb.py` | YOLO OBB 检测 + SAM 精细分割，输出结构化数据 |
| 数据模型层 | `schemas/detection.py` | 定义请求/响应的 Pydantic 数据结构，自动校验和文档生成 |

### 9.3 架构设计优点
1. **职责单一，边界清晰** — 每层只负责一件事，API 层只管接请求返回，服务层只管业务流程，算法层只管模型推理，不存在逻辑杂糅。
2. **独立修改，互不影响** — 更换检测算法只动 services 层，调整接口参数只动 endpoints 和 schemas，修改下载逻辑只动 services，其他层完全不用改。
3. **可单独测试** — 每一层都可以独立编写单元测试，不需要启动整个 FastAPI 服务，定位问题更快。
4. **模型懒加载缓存** — 首次请求才加载 YOLO 和 SAM 大模型，后续请求复用缓存，避免重复加载耗时，启动速度快。
5. **单图错误隔离** — 批量请求中某张图片下载或检测失败，只记录该图的 error 字段，不影响其他图片正常处理，不会整批失败。
6. **便于团队协作** — 后端工程师和算法工程师可以并行开发，各自负责对应层级，通过约定好的数据结构对接即可。
7. **结构化数据返回** — Pydantic 统一数据模型，自动生成 Swagger 文档，前端对接有明确的字段规范，类型安全。

## 十、API 接口速查
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/health` | 健康检查 |
| POST | `/api/v1/detect/tree` | 提交图片链接，同步返回识别结果 |

**POST 请求体示例**：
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

### 10.1 响应字段说明
**单图层级（results 内单个元素）**
| 字段 | 类型 | 说明 |
|------|------|------|
| image_id | string | 图片临时唯一标识 ID |
| width | int | 原图原始像素宽度 |
| height | int | 原图原始像素高度 |
| objects | array | 检测分割出的树冠目标数组 |
| error | string/null | 错误信息，无错误时为 null |

**单棵树冠层级（objects 内单个元素）**
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 树冠编号，从 1 开始递增 |
| class_name | string | 目标类别名称（固定为 tree_crown） |
| confidence | float | 置信度（0~1，越接近 1 越准确） |
| obb | array | 旋转包围盒，4 个顶点坐标 `[[x,y],...]` |
| polygon | array | 树冠分割轮廓多边形，连续像素坐标点数组，首尾闭合 |
| mask_area | int | 树冠分割区域像素总面积 |

### 10.2 坐标基准说明
polygon 和 obb 坐标基于缩放后的小图（最长边 1024px），前端需根据 `width/height` 按比例还原到原图：
```javascript
const scaleX = displayW / apiW;
const scaleY = displayH / apiH;
point[0] *= scaleX;
point[1] *= scaleY;
```

### 10.3 异常处理
| 场景 | 返回 |
|------|------|
| 图片链接无法访问 | `error: "图片下载失败"` |
| 图片内无树冠 | `objects: []`，`error: null` |
| 服务内部错误 | HTTP 500 |
