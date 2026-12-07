# DocuMind · 知识库智能问答系统

> 把一堆 PDF 变成能对话的知识库。上传文档 → 自动解析切分 → 混合检索 → 带引用来源的流式回答。

**技术栈**：`FastAPI` · `Vue 3` · `SQLite/PostgreSQL` · `ChromaDB` · `BM25` · `RAG`

**当前进度**：M1~M4 完成、M5 的评测部分完成 · 后端 / 前端 / 量化指标齐了，剩下容器化与部署（本机无 Docker）

---

## 它解决什么问题

知识点散落在几十份 PDF、Word、笔记里，想找一句话要翻半小时。DocuMind 把这些文档变成可检索的索引，你用自然语言提问，它给出答案并标注「这句话出自第 3 份文档第 12 页」——**可核查，不瞎编**。

## 核心功能

| 能力 | 说明 | 状态 |
| --- | --- | --- |
| 账号体系 | 注册 / 登录 / JWT 鉴权 | ✅ |
| 知识库管理 | 多库隔离、增删改查、文档计数 | ✅ |
| 文档解析 | 支持 PDF / DOCX / Markdown / TXT，保留页码与段落位置 | ✅ |
| 智能切分 | 按语义边界分块 + 重叠窗口，避免上下文被切断 | ✅ |
| 混合检索 | 向量检索（语义）+ BM25（关键词）双路召回，RRF 融合排序 | ✅ |
| 重排序 | 对 Top-N 召回结果做精排，取 Top-K 送进大模型；支持 none / lexical / llm 三种策略 | ✅ |
| 引用溯源 | 回答中每个论断标注 `[1]` `[2]`，响应体返回结构化 sources | ✅ |
| 流式输出 | SSE 逐段返回，先推引用列表再推正文增量 | ✅ |
| 可视化界面 | Vue3 工作台：知识库侧栏、拖拽上传、流式对话、引用展开、耗时显示 | ✅ |
| 效果评测 | 内置评测脚本，输出 Hit Rate、MRR，量化检索质量 | ✅ |

## 已实现接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 |
| POST | `/api/v1/auth/register` | 注册（用户名 / 邮箱唯一） |
| POST | `/api/v1/auth/login` | 登录，返回 JWT（表单提交） |
| GET | `/api/v1/auth/me` | 当前用户 |
| POST | `/api/v1/knowledge-bases` | 创建知识库 |
| GET | `/api/v1/knowledge-bases` | 分页列表（含文档数） |
| GET | `/api/v1/knowledge-bases/{id}` | 详情 |
| PATCH | `/api/v1/knowledge-bases/{id}` | 更新 |
| DELETE | `/api/v1/knowledge-bases/{id}` | 删除（级联清理文档与索引） |
| POST | `/api/v1/knowledge-bases/{id}/documents` | 上传文档（multipart） |
| GET | `/api/v1/knowledge-bases/{id}/documents` | 文档列表 |
| GET | `/api/v1/knowledge-bases/{id}/documents/{doc_id}` | 详情与处理状态 |
| POST | `/api/v1/knowledge-bases/{id}/documents/{doc_id}/reprocess` | 重建索引 |
| DELETE | `/api/v1/knowledge-bases/{id}/documents/{doc_id}` | 删除文档 |
| POST | `/api/v1/knowledge-bases/{id}/chat` | 知识库问答，一次性返回答案 + 引用 |
| POST | `/api/v1/knowledge-bases/{id}/chat/stream` | 知识库问答，SSE 流式（sources → delta → done） |
| POST | `/api/v1/knowledge-bases/{id}/reindex` | 手动失效 BM25 索引，下次查询自动重建 |

## 检索效果评测

光说「混合检索更准」没用，得拿数字说话。同一套 25 条问答对（覆盖计算机网络、数据库、操作系统、软件工程、HTTP 五类语料），对比两种策略：

| 策略 | Hit@1 | Hit@3 | Hit@5 | MRR | 平均检索耗时 |
| --- | --- | --- | --- | --- | --- |
| 纯向量（ChromaDB） | 76.0% | 96.0% | 96.0% | 0.847 | 30 ms |
| 混合检索（向量 + BM25 + 重排） | **100%** | **100%** | **100%** | **1.000** | 78 ms |

纯向量唯一漏掉的是「JWT 由哪三部分组成」——语义上和「认证 / 令牌」更近的片段排在了前面，而 BM25 直接命中了 `头部 / 载荷 / 签名` 这些专有名词。代价是每次检索多花约 48 ms，相比一次模型调用（1 秒以上）可以忽略。

复现方式：

```bash
cd backend
python scripts/prepare_eval_corpus.py   # 建库并上传 docs/eval/corpus 下的语料
python scripts/evaluate.py              # 输出 Hit@k / MRR，并写 docs/eval/report.md
```

> 语料只有 12 个块，指标偏乐观；这份数据真正能说明的是**同一套题目下两种策略的差距**，而不是绝对水平。详细说明见 [docs/eval/report.md](docs/eval/report.md)。

## 架构

```mermaid
flowchart LR
    U[浏览器 Vue3] -->|HTTP / SSE| A[FastAPI]
    A --> DB[(SQLite / PostgreSQL)]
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
| 前端 | Vue 3 + Vite + Pinia + vue-router（手写深色主题） |
| 后端 | FastAPI + SQLAlchemy 2.0（异步）+ Pydantic v2 |
| 数据库 | SQLite（开发） / PostgreSQL（生产） |
| 向量检索 | ChromaDB（开发） / pgvector（生产） |
| 关键词检索 | rank_bm25 |
| Embedding | fastembed（本地 CPU 推理，免 API） |
| 大模型 | 任意 OpenAI 兼容 API（DeepSeek / 通义 / Ollama 本地） |
| 部署 | Docker Compose + Nginx |

## 快速开始

```bash
# 1. 克隆
git clone <你的仓库地址> && cd documind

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

Windows 下也可以直接运行根目录的 `start-backend.ps1`。

前端（另开一个终端）：

```bash
cd frontend
npm install
npm run dev
```

打开 <http://127.0.0.1:5173>，用测试账号 `demo / Demo123456` 登录即可。开发期 Vite 已把 `/api` 代理到 `127.0.0.1:8000`，前端不用再配跨域。

启动后访问 <http://127.0.0.1:8000/docs>，点右上角 **Authorize** 填入账号密码即可调试需要登录的接口。

> 首次启动会自动建表（`create_all`）。开发阶段够用，进入生产再引入 Alembic 做迁移。

> **首次上传文档时会下载嵌入模型**（bge-small-zh-v1.5，约 100 MB），从 HuggingFace 拉取。国内直连不通，代码里已默认走 `hf-mirror.com` 镜像；如需换源，设置环境变量 `HF_ENDPOINT`。

## 项目结构

```
documind/
├── backend/
│   ├── scripts/
│   │   ├── evaluate.py           # Hit@k / MRR 评测
│   │   └── prepare_eval_corpus.py # 准备评测语料
│   └── app/
│       ├── main.py           # 应用入口 + 建表
│       ├── core/
│       │   ├── config.py     # 全局配置
│       │   └── security.py   # bcrypt 哈希 + JWT
│       ├── db/
│       │   ├── base.py       # ORM 基类
│       │   └── session.py    # 引擎与会话
│       ├── models/           # User / KnowledgeBase / Document
│       ├── schemas/          # 请求响应模型
│       ├── services/
│       │   ├── parser.py     # PDF / DOCX / MD / TXT 解析
│       │   ├── chunker.py    # 语义切分 + 重叠
│       │   ├── embedding.py  # fastembed 本地向量化
│       │   ├── vector_store.py  # ChromaDB 封装
│       │   ├── bm25_index.py # jieba 分词 + BM25 倒排（进程内缓存）
│       │   ├── retrieval.py  # 双路召回 + RRF 融合
│       │   ├── rerank.py     # 重排：none / lexical / llm
│       │   ├── llm.py        # OpenAI 兼容客户端（流式 + 非流式）
│       │   ├── chat_service.py  # 问答编排：检索 → Prompt → 生成 → 引用
│       │   └── document_service.py  # 解析入库流水线
│       └── api/
│           ├── deps.py       # 鉴权依赖
│           └── v1/           # 路由：auth / knowledge_bases / documents / chat
├── frontend/                 # Vue3 + Vite
│   ├── src/
│   │   ├── views/            # LoginView / WorkspaceView
│   │   ├── components/       # ChatPanel（SSE 渲染）/ DocumentPanel（上传轮询）
│   │   ├── api/index.js      # axios 封装 + 手写 SSE 解析
│   │   ├── stores/auth.js    # Pinia 登录态
│   │   └── router/
│   └── vite.config.js        # /api 代理到后端
├── docs/
│   ├── eval/                 # 评测集、语料、报告
│   ├── ROADMAP.md            # 分阶段开发计划
│   └── RESUME-NOTES.md       # 简历写法与面试追问
├── samples/                  # 本地测试素材（不提交）
└── requirements.txt
```

## 开发路线图

详见 [docs/ROADMAP.md](docs/ROADMAP.md)。M1~M4 完成、M5 的评测部分完成，剩下 Docker 一键起与部署。

## License

MIT
