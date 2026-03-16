# RAG 知识库 API 接口文档

## 1. 基础信息

- **Base URL**: 
  - 开发环境: `http://localhost:5001`
  - 局域网/生产: `http://<服务器IP>:5001`
- **协议**: HTTP
- **数据格式**: JSON
- **字符编码**: UTF-8

## 2. 鉴权与安全

- **鉴权**: 当前为开放接口 (无 Token 验证)。
- **CORS**: 已开启全允许 (`Access-Control-Allow-Origin: *`)，支持前端跨域调用。

## 3. 接口列表

### 3.1 语义搜索 (`/api/search`)

通过自然语言问题搜索知识库中的相关片段。

- **方法**: `POST`
- **Content-Type**: `application/json`

#### 请求参数

| 字段名 | 类型 | 必填 | 说明 | 示例 |
| :--- | :--- | :--- | :--- | :--- |
| `query` | string | 是 | 用户的问题或查询语句 | "生态保护红线划定规则" |
| `top_k` | integer | 否 | 返回的最相关结果数量，默认 5 | 3 |

#### 响应示例

```json
{
    "success": true,
    "query": "什么是生态保护红线？",
    "count": 2,
    "results": [
        {
            "id": 102,
            "file_name": "生态保护红线划定指南.pdf",
            "page_number": 5,
            "content": "生态保护红线是指...",
            "similarity": 0.8912
        }
    ]
}
```

---

### 3.2 文件名搜索 (`/api/search/filename`)

**快速搜索文档文件名**，无需加载嵌入模型，响应速度极快。

- **方法**: `POST`
- **Content-Type**: `application/json`

#### 请求参数

| 字段名 | 类型 | 必填 | 说明 | 示例 |
| :--- | :--- | :--- | :--- | :--- |
| `query` | string | 是 | 文件名关键词 | "规划" |
| `limit` | integer | 否 | 返回的最大结果数量，默认 20 | 10 |

#### 响应示例

```json
{
    "success": true,
    "query": "规划",
    "count": 3,
    "documents": [
        {
            "id": 66,
            "file_name": "旬阳市人民防空专项规划（2021-2030）.pdf",
            "total_pages": 45,
            "created_at": "2023-11-15 14:22:00"
        }
    ]
}
```

---

### 3.3.1 获取文档列表 (`/api/documents`) (知识库浏览器专用)

获取知识库中所有已导入的文档记录，按上传时间倒序排列。

- **方法**: `GET`
- **基础路径**: `http://localhost:5002` (注意：此接口在数据浏览器服务 5002 端口)

#### 响应结构

| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| `success` | boolean | 请求是否成功 |
| `documents` | array | 文档列表 |

#### 文档字段说明 (Document Object)

| 字段名字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `id` | integer | 数据库主键 ID |
| `file_name` | string | 原始文件名 |
| `total_pages` | integer | PDF 总页数 |
| `created_at` | string | 上传时间 (ISO 时间戳) |
| `doc_year` | string | **自动提取**的年份标签 (如 "2021") |
| `doc_city` | string | **自动提取**的市级标签 (如 "商洛市") |
| `doc_category` | string | **手动选择**的库分类标签 (如 "专项债文库") |

#### 响应示例

```json
{
    "success": true,
    "documents": [
        {
            "id": 1,
            "file_name": "2021年商洛市商州区老旧小区改造专项债券项目实施方案.pdf",
            "total_pages": 37,
            "created_at": "2026-03-10T15:30:00.000000",
            "doc_year": "2021年",
            "doc_city": "商洛市",
            "doc_category": "专项债文库"
        }
    ]
}
```

---

### 3.3.2 批量删除文档 (`/api/documents/batch_delete`)

一次性删除多个文档记录，并清理关联的文本块、表格和图片数据。

- **方法**: `POST`
- **基础路径**: `http://localhost:5002`

#### 请求参数 (JSON)

| 字段名 | 类型 | 必填 | 说明 |
| :--- | :--- | :--- | :--- |
| `ids` | array | 是 | 需要删除的文档 ID 列表, 例: `[1, 2, 3]` |

#### 响应示例

```json
{ "success": true }
```

---

### 3.3.3 重组排序文档 ID (`/api/documents/reset_ids`)

当文档被删除后，补齐自增 ID 产生的跳跃断层，将所有现存记录重新从 1 开始顺延打标，并同步所有外键引用。

- **方法**: `POST`
- **基础路径**: `http://localhost:5002`

#### 响应示例

```json
{ "success": true, "message": "已成功重组 42 个文档 ID。" }
```

---

### 3.4.1 文件上传与自动打标 (`/api/upload`)

支持批量长传 PDF 文件。系统后台会自动通过正则表达式和专属词典（大陕西词库精细过滤）提取文件名中的“年份”与“城市”属性，并行处理入库。

- **方法**: `POST`
- **基础路径**: `http://localhost:5000` 
- **Content-Type**: `multipart/form-data`

#### URL 参数

| 字段名 | 类型 | 必填 | 说明 |
| :--- | :--- | :--- | :--- |
| `replace` | boolean | 否 | 如果指定为 `true`，系统会删除同名旧文件及其附属所有向量与图片数据，进行覆盖更新 |

#### 请求参数 (Form Data)

| 字段名 | 类型 | 必填 | 说明 |
| :--- | :--- | :--- | :--- |
| `file` | file | 是 | 上传的 PDF 文件对象 |
| `doc_category` | string | 否 | 手动选择的文件分类大类 (如传入 "全部" 将忽略写入) |
| `doc_year_override` | string | 否 | 手指覆盖指定年份，可选：`auto`(正则提取)、`none`(跳过)、或者具体年份(如`2026年`) |
| `doc_city_override` | string | 否 | 手指覆盖指定地市，可选：`auto`(智能地市词典推断)、`none`(跳过)、或者具体地市名称 |

---

### 3.4.2 检查重名文件 (`/api/check_duplicate`)

在执行正式批量上传前，前端请求此接口鉴别列表中是否有数据库内已知的重名字段，以决定前端 UI 是否展示冲突告警（覆盖 / 跳过）。

- **方法**: `POST`
- **基础路径**: `http://localhost:5000` 

#### 请求参数 (JSON)

| 字段名 | 类型 | 必填 | 说明 |
| :--- | :--- | :--- | :--- |
| `filenames` | array | 是 | 待判定重复名单的文件名列表 |

#### 响应示例

```json
{
    "success": true,
    "duplicates": [ "2021年商洛市商州区老旧小区改造专项债券项目实施方案.pdf" ]
}
```

---

### 3.4 文档预览/下载 (`/api/download/<doc_id>`)

直接从数据库获取原始 PDF 文件流。支持通过参数控制是 **预览** 还是 **下载**。

- **方法**: `GET`
- **URL 参数**: 
    - `doc_id`: 文档 ID
    - `disposition`: (可选) 控制打开方式
        - `inline`: **预览** (默认)
        - `attachment`: **下载**

#### 响应说明
- **Content-Type**: `application/pdf`
- **Body**: 二进制 PDF 文件流

#### 前端集成示例
1. **预览按钮** (新窗口打开):
   `window.open('http://.../api/download/105?disposition=inline', '_blank')`

2. **下载按钮** (强制下载文件):
   `window.open('http://.../api/download/105?disposition=attachment', '_self')`

---

### 3.5 获取统计信息 (`/api/stats`)

获取知识库的整体统计数据（文档数、切片数、向量化进度等）。

- **方法**: `GET`

#### 响应示例

```json
{
    "success": true,
    "stats": {
        "total_documents": 5,
        "total_chunks": 450,
        "embedding_coverage": "100.0%"
    }
}
```

---

### 3.6 健康检查 (`/api/health`)

检测服务是否存活。

- **方法**: `GET`

#### 响应示例
```json
{ "status": "ok", "message": "服务运行正常" }
```

## 4. 状态码说明

| 状态码 | 说明 |
| :--- | :--- |
| 200 | 请求成功 |
| 400 | 参数错误 (如缺少 `query`) |
| 404 | 资源不存在 (如文档 ID 无效) |
| 500 | 服务器内部错误 |
