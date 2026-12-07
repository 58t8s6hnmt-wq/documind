# DocuMind · 知识库智能问答系统

> 把一堆 PDF 变成能对话的知识库。上传文档 → 自动解析切分 → 混合检索 → 带引用来源的流式回答。

**技术栈**：`FastAPI` · `Vue 3` · `SQLite/PostgreSQL` · `ChromaDB` · `BM25` · `RAG`

---

## 它解决什么问题

知识点散落在几十份 PDF、Word、笔记里，想找一句话要翻半小时。DocuMind 把这些文档变成可检索的索引，你用自然语言提问，它给出答案并标注「这句话出自第 3 份文档第 12 页」——**可核查，不瞎编**。

## 核心功能

| 能力 | 说明 |
| --- | --- |
| 文档解析 | 支持 PDF / DOCX / Markdown / TXT，保留页码与段落位置 |
| 智能切分 | 按语义边界分块 + 重叠窗口，避免上下文被切断 |
| 混合检索 | 向量检索（语义）+ BM25（关键词）双路召回，RRF 融合排序 |
| 重排序 | 对 Top-N 召回结果做精排，取 Top-K 送进大模型 |
| 引用溯源 | 回答中每个论断标注 `[1]` `[2]`，前端可点击跳回原文片段 |
| 流式输出 | SSE 逐字返回，首字延迟控制在 1 秒内 |
| 多库隔离 | 每个知识库独立索引，不同课程 / 项目互不串味 |
| 效果评测 | 内置评测脚本，输出 Hit Rate、MRR，量化检索质量 |

## 架构

```mermaid
flowchart LR
    U[浏览器 Vue3] -->|HTTP / SSE| A[FastAPI]
    A --> P[文档解析器<br/>PDF / DOCX / MD]
    P --> C[分块器<br/>语义切分 + 重叠]
    C --> E[Embedding]
    E --> V[(向量库 ChromaDB)]
    C --> B[(BM25 倒排索引)]
    A -->|提问| R{混合检索<br/>RRF 融合}
    V --> R
    B --> R
    R --> RR[重排序 Rerank]
    RR --> L[LLM 生成]
    L -->|SSE 流式| U
```

## 技术栈

| 层 | 选型 |
| --- | --- |
| 前端 | Vue 3 + Vite + Pinia + Element Plus |
| 后端 | FastAPI + SQLAlchemy 2.0 + Pydantic v2 |
| 数据库 | SQLite（开发） / PostgreSQL（生产） |
| 向量检索 | ChromaDB（开发） / pgvector（生产） |
| 关键词检索 | rank_bm25 |
| Embedding | fastembed（本地 CPU 推理，免 API） |
| 大模型 | 任意 OpenAI 兼容 API（DeepSeek / 通义 / Ollama 本地） |
| 部署 | Docker Compose + Nginx |

## 快速开始

```bash
# 1. 克隆
# git clone <你的仓库地址> && cd documind

# 2. 虚拟环境
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# 3. 依赖
pip install -r requirements.txt

# 4. 配置
copy .env.example .env        # Windows
# cp .env.example .env        # macOS / Linux
# 然后填入 LLM_API_KEY

# 5. 启动
cd backend
uvicorn app.main:app --reload --port 8000
```

打开 <http://127.0.0.1:8000/docs> 查看接口文档。

## 项目结构

```
documind/
├── backend/
│   └── app/
│       ├── main.py           # 应用入口
│       ├── core/
│       │   └── config.py     # 全局配置
│       ├── api/              # 路由层（待建）
│       ├── services/         # 业务逻辑：解析 / 切分 / 检索 / 生成
│       ├── models/           # ORM 模型
│       └── schemas/          # 请求响应模型
├── frontend/                 # Vue3 前端（待建）
├── docs/
│   ├── ROADMAP.md            # 分阶段开发计划
│   └── RESUME-NOTES.md       # 简历写法与面试追问
└── requirements.txt
```

## 开发路线图

详见 [docs/ROADMAP.md](docs/ROADMAP.md)。五个里程碑：骨架 → 解析入库 → 检索问答 → 前端 → 工程化上线。

## License

MIT
