# ScholarNet — 论文知识图谱工具

## What This Is

类似 Connected Papers 的学术论文学术搜索、相关论文召回和交互式知识图谱展示工具。用户输入论文标题、arXiv ID 或 DOI，系统自动识别论文、召回相关论文、构建带社区检测的知识图谱，并提供多维度排序和筛选。当前默认数据源为 arXiv API，支持切换到 OpenAlex。

## Core Value

让研究者从一篇种子论文出发，快速发现和探索其学术关联网络——不只是引用，而是语义、结构、主题多维度关联。

## Requirements

### Validated

<!-- 已实现并验证的功能 -->

- ✓ 论文搜索（标题/arXiv ID/DOI） — existing
- ✓ 论文解析（paper_id > DOI > title 优先级） — existing
- ✓ 相关论文召回（关键词/引用/作者/主题多策略） — existing
- ✓ 多信号排序（语义35% + 引用25% + 结构20% + 主题作者10% + 时效10%） — existing
- ✓ 知识图谱构建（边构建、稀疏化、Louvain社区检测） — existing
- ✓ 交互式图谱展示（ECharts力导向图、单击选论文、双击扩图） — existing
- ✓ 图谱筛选（节点数/年份/社区/边强度/排序） — existing
- ✓ 双数据源（arXiv + OpenAlex） — existing
- ✓ API缓存（内存 + pickle持久化） — existing
- ✓ 结构化日志 — Validated in Phase 1: INFRA-01
- ✓ API重试与熔断 — Validated in Phase 1: INFRA-02, INFRA-03

### Active

<!-- v1 新增需求 -->

- [ ] 论文收藏/书签 — 保存感兴趣的论文到个人收藏夹，跨会话持久化
- [ ] 引用导出 — 支持 BibTeX/APA/MLA 格式导出论文引文
- [ ] 论文对比 — 选择两篇论文并排展示摘要、引用关系、重叠主题
- [ ] 搜索历史 — 记录历史查询，快速复访之前搜索的论文
- [ ] 语义搜索增强 — 启用 sentence-transformers（后端已内置但默认关闭），提升匹配精度
- [ ] 智能推荐 — 基于已浏览/收藏论文，推荐相关新论文
- [ ] 论文时间线 — 按年份可视化论文分布
- [ ] API重试与熔断 — 对 arXiv/OpenAlex 调用加入重试、指数退避、熔断机制 — Validated in Phase 1
- [ ] 引文路径查找 — 输入两篇论文，找出最短引用链路

### Out of Scope

- 批量搜索 — v2 考虑，当前单篇搜索已够用
- 图谱导出为图片 — v2 考虑
- 布局切换（径向/层次） — v2 考虑
- 深色模式 — v2 考虑
- 移动端适配 — v2 考虑
- 作者图谱 — v2 考虑，需要额外的作者维度数据

## Context

- 项目已有可运行的 MVP，包含 FastAPI 后端 + React 前端
- 后端已有完整的搜索→召回→排序→图谱构建流水线
- 语义模型已内置（sentence-transformers）但默认关闭（SCHOLAR_SEMANTIC_MODEL_ENABLED=false）
- arXiv 模式下无引文数据（cited_by_count=0，referenced_works 为空），图谱依赖内容相似度
- OpenAlex 模式下有完整引文网络
- 结构化日志已实现（structlog JSON）、API重试（tenacity）、熔断器已实现
- 前端 UI 文案为中文

## Constraints

- **数据源**: 默认 arXiv（无引文），可切 OpenAlex（有引文但需 mailto）
- **技术栈**: 后端 Python 3.10+ / FastAPI，前端 React 18 / TypeScript / Vite / ECharts
- **部署**: 当前仅本地开发，无生产部署
- **缓存**: 当前基于 pickle，不支持 Redis 等外部缓存
- **无用户系统**: 当前无认证、无用户概念，收藏/历史需先建立用户模型

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| 双数据源（arXiv + OpenAlex） | arXiv 无引文但响应快，OpenAlex 有引文但需邮箱 | — Pending |
| 语义模型 lazy-load | 避免启动时加载大模型，按需加载 | ✓ Good |
| Provider Factory 模式 | 配置切换数据源，不改动业务代码 | ✓ Good |
| 前端 URL 参数作为跨页状态 | 无需全局状态管理 | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-04-21 after Phase 1 completion*
