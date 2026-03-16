# Label Studio ML Backend

一个基于 FastAPI 的 Label Studio 预标注后端服务。

当前项目不依赖 `label-studio-ml` SDK，而是直接实现 Label Studio ML Backend 需要的核心接口，用于给图片任务生成预标注结果。现有能力包括：

- 图片下载
- 图片质量检测
- 调用兼容 OpenAI Chat Completions 的多模态模型做识别
- 按 Label Studio 结果格式返回预标注

## 1. 项目结构

```text
app/
  api/          HTTP 路由
  core/         配置与常量
  schemas/      请求/响应模型
  services/     图片下载、质检、LLM 推理
  utils/        Label Studio 结果拼装
app/main.py     FastAPI 入口
requirements.txt
.env.example
```

## 2. 运行流程

`/predict` 的处理链路如下：

1. 从 Label Studio 任务数据中读取图片字段，默认字段名为 `image`
2. 下载图片
3. 使用 OpenCV 做基础质检
4. 如果配置了 LLM，则调用兼容 OpenAI `/chat/completions` 的多模态接口
5. 将质检结果和识别结果转换成 Label Studio 预标注 JSON

如果没有配置 LLM，服务仍然可以运行，此时会根据图片 URL 名称做一个非常轻量的兜底分类。

## 3. 环境要求

- Python 3.10+
- Windows / Linux / macOS 均可
- 建议使用虚拟环境

## 4. 安装依赖

### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 5. 环境变量配置

先复制配置模板：

### Windows PowerShell

```powershell
Copy-Item .env.example .env
```

### macOS / Linux

```bash
cp .env.example .env
```

然后按需修改 `.env`。

### 基础配置

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `APP_NAME` | 服务名 | `Label Studio ML Backend` |
| `APP_ENV` | 环境标识 | `dev` |
| `APP_HOST` | 监听地址 | `0.0.0.0` |
| `APP_PORT` | 监听端口 | `8000` |
| `APP_DEBUG` | 是否调试模式 | `false` |
| `MODEL_VERSION` | 返回给 Label Studio 的模型版本 | `v0.1.0` |

### Label Studio 相关

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `LABEL_STUDIO_URL` | Label Studio 地址，用于拼接相对图片 URL | 空 |
| `LABEL_STUDIO_API_TOKEN` | 下载受保护图片时使用的 Token | 空 |
| `IMAGE_FIELD_NAME` | 任务数据里的图片字段名 | `image` |
| `MAX_CONCURRENCY` | 并发处理任务数 | `5` |

说明：

- 当任务中的图片地址是完整 URL 时，直接使用
- 当图片地址是相对路径且配置了 `LABEL_STUDIO_URL` 时，会自动拼成完整地址
- 下载图片时优先使用 `LABEL_STUDIO_API_TOKEN`
- 如果未配置 `LABEL_STUDIO_API_TOKEN`，会尝试透传 `/predict` 请求头中的 `Authorization`

### LLM 相关

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `LLM_BASE_URL` | 兼容 OpenAI Chat Completions 的服务地址 | 空 |
| `LLM_API_KEY` | LLM 密钥 | 空 |
| `LLM_MODEL` | 模型名称 | 空 |
| `LLM_TIMEOUT_SEC` | 请求超时秒数 | `30` |
| `LLM_IMAGE_INPUT_MODE` | 图片传入方式，支持 `base64` / `url` | `base64` |

说明：

- 代码实际请求的路径是：`{LLM_BASE_URL}/chat/completions`
- 如果 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL` 有任意一个为空，则不会发起 LLM 调用
- `base64` 模式会把图片转成 Data URL 放进多模态消息
- `url` 模式会把图片 URL 直接传给模型服务

### 图片质量阈值

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `QUALITY_MIN_RESOLUTION` | 最短边最小阈值 | `512` |
| `QUALITY_BLUR_THRESHOLD` | 模糊阈值 | `80` |
| `QUALITY_DARK_THRESHOLD` | 过暗阈值 | `40` |
| `QUALITY_BRIGHT_THRESHOLD` | 过亮阈值 | `220` |

## 6. 启动服务

### 方式一：直接用 uvicorn 启动

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

如果你希望严格跟随 `.env` 中的端口配置，可以把命令里的端口改成对应值。

### 方式二：生产模式启动

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

启动后可访问：

- 根路径：`http://127.0.0.1:8000/`
- 健康检查：`http://127.0.0.1:8000/health`
- OpenAPI 文档：`http://127.0.0.1:8000/docs`

## 7. API 说明

### `GET /`

返回服务基础信息。

示例响应：

```json
{
  "service": "Label Studio ML Backend",
  "status": "running",
  "model_version": "v0.1.0"
}
```

### `GET /health`

用于健康检查。

### `POST /setup`

返回后端已就绪的信息，供 Label Studio 初始化时调用。

### `POST /predict`

核心预标注接口。

请求体示例：

```json
{
  "tasks": [
    {
      "id": 1,
      "data": {
        "image": "/data/local-files/?d=demo/test.jpg"
      }
    }
  ],
  "project": 1,
  "label_config": "<View>...</View>",
  "params": {}
}
```

响应体结构：

```json
{
  "results": [
    {
      "model_version": "v0.1.0",
      "score": 0.8,
      "result": []
    }
  ],
  "model_version": "v0.1.0"
}
```

### `POST /train`

当前未实现，只返回占位结果。

## 8. Label Studio 对接方式

在 Label Studio 中创建或编辑 ML Backend 时，将后端地址指向你的服务，例如：

```text
http://127.0.0.1:8000
```

通常需要保证以下几点：

- Label Studio 能访问到这个地址
- `/setup` 和 `/predict` 可以正常返回
- `IMAGE_FIELD_NAME` 与任务数据中的图片字段名一致
- 结果中的 `from_name`、`to_name`、`type` 必须与标注配置匹配

当前代码默认输出以下标注控件名：

- `quality`
- `chinese_name`
- `latin_name`
- `category`
- `insect_view`
- `plant_view`

默认目标图片控件名来自 `IMAGE_FIELD_NAME`，默认值为 `image`。

如果你的 Label Studio XML 使用的是你发来的那套配置，那么当前后端的结果字段设计是匹配的。

## 9. 结果生成逻辑

### 质量检测

质检基于 OpenCV，当前会输出以下三类之一：

- `Pass (合格)`
- `Reject: 模糊/分辨率低`
- `Reject: 曝光不良/严重遮挡`

### LLM 输出字段

LLM 期望返回一个 JSON 对象，包含：

```json
{
  "chinese_name": "中文名",
  "latin_name": "拉丁学名",
  "category": "Insect (...) 或 Weed (...)",
  "insect_view": [],
  "plant_view": []
}
```

如果模型未配置或返回异常，系统会回退到兜底逻辑：

- 物种名称填 `UNKNOWN`
- 根据图片 URL 中是否包含 `insect`、`bug`、`moth`、`beetle`、`fly`、`ant` 等关键词做简单分类

## 10. 常见问题

### 1. `/predict` 返回空结果

常见原因：

- 任务数据里没有图片字段
- `IMAGE_FIELD_NAME` 与真实字段名不一致
- 图片下载失败
- LLM 调用失败且最终进入异常兜底

建议优先检查：

- 请求体中的 `tasks[].data`
- `LABEL_STUDIO_URL`
- `LABEL_STUDIO_API_TOKEN`
- 服务日志

### 2. Label Studio 里图片能看到，但后端下载失败

这通常说明：

- 后端机器无法访问 Label Studio 地址
- 图片 URL 是相对路径，但 `LABEL_STUDIO_URL` 没配对
- 图片需要认证，但 Token 没配

### 3. LLM 不生效

检查以下变量是否都已配置：

- `LLM_BASE_URL`
- `LLM_API_KEY`
- `LLM_MODEL`

并确认你的模型服务兼容 OpenAI Chat Completions 多模态输入格式。

## 11. 本地开发建议

- 调试时先不接 LLM，只验证图片拉取和质检链路
- 先用 `/docs` 手动调用 `/predict`
- 确认 Label Studio 中的 XML 配置与后端输出字段一致后，再联调预标注

## 12. 后续可扩展方向

- 增加更细的异常日志
- 增加结构化日志与请求追踪
- 给 `/train` 实现真实训练流程
- 支持从 `label_config` 动态解析控件名，而不是写死常量
- 为质检和结果构建补测试
