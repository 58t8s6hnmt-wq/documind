# 开发路线图

每个里程碑都有明确的验收标准，完成一个就算一个，简历上可写的东西也随之增加。

## M1 · 骨架跑通（1 周）✅ 已完成

- [x] 项目结构、配置中心、健康检查接口
- [x] SQLAlchemy 接入，User / KnowledgeBase / Document 三张表
- [x] JWT 登录注册

**验收**：`uvicorn` 起服务，`/api/health` 返回 ok，`/docs` 能调试接口。

已完成接口：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/auth/register` | 注册（用户名 / 邮箱唯一校验） |
| POST | `/api/v1/auth/login` | 登录，返回 JWT |
| GET | `/api/v1/auth/me` | 当前用户 |
| POST | `/api/v1/knowledge-bases` | 创建知识库 |
| GET | `/api/v1/knowledge-bases` | 分页列表（含文档数） |
| GET | `/api/v1/knowledge-bases/{id}` | 详情 |
| PATCH | `/api/v1/knowledge-bases/{id}` | 更新 |
| DELETE | `/api/v1/knowledge-bases/{id}` | 删除（级联清理文档） |

## M2 · 文档解析与入库（2 周）✅ 已完成

- [x] 上传接口，文件落盘 + 校验（大小、类型、去重）
- [x] 解析器：PyMuPDF 读 PDF、python-docx 读 Word、直接读 MD/TXT
- [x] 分块器：按句子边界切，带 overlap，记录 chunk 的页码/段落偏移
- [x] 异步任务：解析不阻塞请求（BackgroundTasks → 后续换 Celery）
- [x] Embedding + 写入 ChromaDB

**验收**：上传一份 50 页 PDF，30 秒内入库，能在接口里按相似度检索到相关段落。

实测数据：

| 项 | 结果 |
| --- | --- |
| 上传接口响应 | 30~40 ms（解析走后台，不阻塞请求） |
| 3 页 PDF 入库 | 约 10 秒（含模型冷启动） |
| Markdown 882 字 | 切成 2 块（489 / 418），块间重叠 25 字 |
| PDF 3 页 | 切成 3 块，页码正确继承 |
| 中文检索 | 「第三范式要求消除什么依赖」命中第 3 页，相似度 0.725 |
| 向量维度 | 512（bge-small-zh-v1.5） |

新增接口：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/knowledge-bases/{id}/documents` | 上传文档（multipart） |
| GET | `/api/v1/knowledge-bases/{id}/documents` | 文档列表 |
| GET | `/api/v1/knowledge-bases/{id}/documents/{doc_id}` | 详情与处理状态 |
| POST | `/api/v1/knowledge-bases/{id}/documents/{doc_id}/reprocess` | 重建索引 |
| DELETE | `/api/v1/knowledge-bases/{id}/documents/{doc_id}` | 删除（清向量 + 清文件） |

## M3 · 检索 + 问答核心（2 周）✅ 已完成

- [x] BM25 索引（rank_bm25 + jieba 分词）
- [x] 双路召回 + RRF 融合
- [x] Rerank（bge-reranker 或 API rerank）
- [x] Prompt 组装：约束「只根据给定片段回答，找不到就说不确定」
- [x] SSE 流式接口 `/api/chat/stream`
- [x] 引用编号回填：答案里的 `[1]` 映射到具体 chunk

**验收**：问一个跨 3 份文档才能回答的问题，答案正确且引用位置准确。

实测数据：

| 项 | 结果 |
| --- | --- |
| 单次问答耗时 | 1.2~1.8 秒（含检索 + 模型生成，非流式） |
| 流式首包 | 约 1.0 秒出 `sources`，随后逐段推增量 |
| 流式粒度 | 一个问题约 37 个 delta 事件，前端可逐字渲染 |
| 双路召回效果 | 「第三范式要求消除什么依赖」Top-2 均被 vector + bm25 同时命中 |
| 精排分差 | 正确片段 0.89，次相关片段 0.17，区分度明显 |
| 引用准确性 | 答案标注 `[1][2]`，对应 PDF 第 3 页原文，页码无误 |
| 无关问题兜底 | 跨库提问（问数据库查计算机网络库）正确返回「根据现有资料无法回答」 |
| 模型守规 | 资料只有分类、没有定义时，模型主动说明「资料未给出定义」而非编造 |

重排策略说明（受网络限制放弃神经 cross-encoder，1.1 GB 模型按 40 KB/s 需 7 小时）：

| 策略 | 说明 |
| --- | --- |
| `none` | 只用 RRF 融合分 |
| `lexical`（默认） | 0.35 × 归一化 RRF + 0.65 × 查询词覆盖度，零成本可解释 |
| `llm` | 让模型给候选打 0~10 分，失败自动退回 lexical |

新增接口：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/knowledge-bases/{id}/chat` | 非流式问答，返回答案 + sources |
| POST | `/api/v1/knowledge-bases/{id}/chat/stream` | SSE 流式问答 |
| POST | `/api/v1/knowledge-bases/{id}/reindex` | 手动失效 BM25 索引 |

## M4 · 前端（2 周）✅ 已完成

- [x] Vue3 + Vite 初始化，登录页
- [x] 知识库列表 / 文档上传（拖拽、进度条、状态轮询）
- [x] 对话页：流式渲染、Markdown 渲染、引用卡片侧栏
- [x] 引用展开 → 查看原文档片段、页码、命中来源

**验收**：完整流程可在浏览器完成，无需碰接口文档。

实测记录：

| 项 | 结果 |
| --- | --- |
| 登录 → 工作台 | 表单登录（OAuth2 form）一次通过，无刷新跳转 |
| 流式渲染 | SSE 逐段追加，首字 640 ms，总耗时 751 ms |
| 引用展示 | 角标 `[1]` 与底部引用卡片对应，显示文件名 / 页码 / 精排分 / 命中来源 |
| 重复片段 | 两份相同 PDF 会让同一段落重复召回，已按正文去重（5 条 → 3 条） |
| 技术栈 | Vue3 + Vite + Pinia + vue-router，手写深色主题，无重型 UI 库 |
| 构建 | `npm run build` 99 个模块，产物 218 kB（gzip 81 kB） |

## M5 · 工程化与上线（1-2 周）进行中

- [x] 评测集（25 条问答对）+ 评测脚本，输出 Hit Rate / MRR / 平均检索耗时
- [ ] Docker Compose 一键起（后端 + 前端 + Nginx）——本机未装 Docker，未验证
- [ ] 部署到云服务器，配域名——需要服务器资源
- [ ] README 补架构图、演示 GIF、性能数据——架构图与性能数据已补，演示 GIF 待录

**验收**：公网可访问，README 上有可点的演示链接和量化指标。

评测结果（25 条问答对，Top-5，语料 12 块）：

| 策略 | Hit@1 | Hit@3 | Hit@5 | MRR | 平均耗时 |
| --- | --- | --- | --- | --- | --- |
| 纯向量（ChromaDB） | 76.0% | 96.0% | 96.0% | 0.847 | 30 ms |
| 混合检索（向量 + BM25 + 重排） | 100% | 100% | 100% | 1.000 | 78 ms |

唯一被纯向量漏掉的是「JWT 由哪三部分组成」：语义最近的片段其实是「认证与缓存」那段，而答案在另一段里；BM25 靠 `头部 / 载荷 / 签名` 三个词直接命中。这说明两路召回互补不是空话——语义强在改述，关键词强在专有名词。

局限：12 个块的候选集很小，指标偏乐观。扩大语料后数值会回落，因此简历上应写「在自建 25 条评测集上」，而不是泛化成「准确率 100%」。

复现：

```bash
cd backend
python scripts/prepare_eval_corpus.py
python scripts/evaluate.py
```

---

## 时间建议

按每天 2 小时算，完整跑完约 8 周。如果想更快出成果，可以先做 M1+M2+M3 的最小闭环（命令行问答），前端最后补。
