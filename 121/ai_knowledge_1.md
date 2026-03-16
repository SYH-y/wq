# 数据库结构文档

**数据库名称**：`ai_knowledge_1`  
**数据库类型**：MySQL  
**主机**：`localhost`（对外服务 API 端口5001）

---

## 📊 数据规模（当前）

| 表名 | 行数 | 说明 |
|:--|--:|:--|
| `documents` | 3,552 | 文档主记录 |
| `doc_texts` | 108,919 | 页级文本内容 |
| `doc_chunks` | 183,931 | 语义向量分块 |
| `doc_tables` | 37,867 | PDF 中的表格 |
| `doc_images` | 326,583 | PDF 中的图片 |
| `rag_query_logs` | 111 | 查询日志 |

---

## 表结构详情

### 1. `documents`（文档主表）

每个导入的 PDF 文件对应一条记录。

| 列名 | 类型 | 可空 | 说明 |
|:--|:--|:--|:--|
| `id` | `int` | NO（PK，自增） | 文档唯一 ID |
| `file_name` | `varchar(255)` | NO | 原始文件名（含.pdf后缀） |
| `upload_time` | `datetime` | YES | 上传时间（默认CURRENT_TIMESTAMP） |
| `total_pages` | `int` | YES | PDF 总页数 |
| `pdf_data` | `longblob` | YES | PDF 原始二进制（可能为NULL，部分旧数据） |
| `doc_year` | `varchar(10)` | YES | 年份标签，如 `2021年` |
| `doc_city` | `varchar(50)` | YES | 地市标签，如 `铜川市` |
| `doc_category` | `varchar(50)` | YES | 分类标签，如 `专项债文库` |

> ⚠️ **注意**：`pdf_data` 字段为 LONGBLOB，查询时**不要在列表接口中 SELECT 此字段**，否则会严重影响性能。只在单文档详情/下载接口中按 ID 读取。

---

### 2. `doc_chunks`（向量分块表 — 语义搜索核心）

每个文档的文本被切割成约 500 字一块，每块生成一个 384 维向量用于语义相似度搜索。

| 列名 | 类型 | 可空 | 说明 |
|:--|:--|:--|:--|
| `id` | `int` | NO（PK，自增） | 块 ID |
| `document_id` | `int` | NO（FK → documents.id） | 所属文档 |
| `page_number` | `int` | YES | 所在页码 |
| `chunk_index` | `int` | YES | 块在页内的顺序索引 |
| `content` | `text` | NO | 块的文本内容（约500字） |
| `embedding` | `json` | YES | 384维语义向量（归一化，JSON数组格式） |
| `token_count` | `int` | YES | 估算 token 数量 |
| `created_at` | `timestamp` | YES | 向量生成时间 |

> 向量搜索原理：查询文本 → 生成384维向量 → 与所有块的 `embedding` 做**余弦相似度**（点积）→ 取 top-k 结果。

---

### 3. `doc_texts`（全文文本表 — 按页存储）

PDF 每一页的原始文本内容，用于文档预览、全文展示。

| 列名 | 类型 | 可空 | 说明 |
|:--|:--|:--|:--|
| `id` | `int` | NO（PK，自增） | ID |
| `document_id` | `int` | YES（FK → documents.id） | 所属文档 |
| `page_number` | `int` | YES | 页码（从1开始） |
| `content` | `longtext` | YES | 该页完整文本内容 |

---

### 4. `doc_tables`（表格数据表）

从 PDF 中提取的结构化表格，以 JSON 形式存储。

| 列名 | 类型 | 可空 | 说明 |
|:--|:--|:--|:--|
| `id` | `int` | NO（PK，自增） | ID |
| `document_id` | `int` | YES（FK → documents.id） | 所属文档 |
| `page_number` | `int` | YES | 表格所在页码 |
| `table_json` | `longtext` | YES | 表格内容（JSON格式，二维数组） |

---

### 5. `doc_images`（图片数据表）

从 PDF 中提取的图片，以二进制存入数据库。

| 列名 | 类型 | 可空 | 说明 |
|:--|:--|:--|:--|
| `id` | `int` | NO（PK，自增） | ID |
| `document_id` | `int` | YES（FK → documents.id） | 所属文档 |
| `page_number` | `int` | YES | 图片所在页码 |
| `image_index` | `int` | YES | 图片在页内的序号（从0开始） |
| `image_data` | `longblob` | YES | 图片二进制数据 |
| `image_ext` | `varchar(10)` | YES | 图片格式，如 `png`、`jpg` |

---

### 6. `rag_query_logs`（搜索查询日志）

记录每次语义搜索的请求信息，用于分析和监控。

| 列名 | 类型 | 可空 | 说明 |
|:--|:--|:--|:--|
| `id` | `int` | NO（PK，自增） | ID |
| `query_text` | `varchar(500)` | YES | 搜索的查询问题（最多500字） |
| `result_count` | `int` | YES | 本次搜索返回的结果数量 |
| `top_chunk_id` | `int` | YES | 最相关的块 ID |
| `similarity_score` | `float` | YES | 最高相似度分数（0~1，越高越相关） |
| `query_time_ms` | `int` | YES | 搜索耗时（毫秒） |
| `created_at` | `timestamp` | YES | 查询时间 |

---

## 表关系图

```
documents (1)
    ├── doc_chunks      (N)  — 通过 document_id 关联
    ├── doc_texts       (N)  — 通过 document_id 关联
    ├── doc_tables      (N)  — 通过 document_id 关联
    └── doc_images      (N)  — 通过 document_id 关联

rag_query_logs — 独立日志表（与 doc_chunks.id 软关联）
```

---

## 对接建议

> **推荐通过 REST API 对接，不建议直连数据库**

| 需求 | 推荐方式 |
|:--|:--|
| 语义搜索 | `POST http://IP:5001/api/search` |
| 文件名搜索 | `POST http://IP:5001/api/search/filename` |
| 获取文档列表 | `GET http://IP:5001/api/documents` |
| 下载/预览PDF | `GET http://IP:5001/api/download/{id}` |
| 统计信息 | `GET http://IP:5001/api/stats` |

详见 [api_docs.md](./api_docs.md) 接口文档。
