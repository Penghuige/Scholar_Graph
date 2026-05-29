# Scholar Graph MVP

类似 Connected Papers 的论文搜索、相关论文召回和交互式图谱展示原型。
当前默认论文数据源为 `arXiv API`，搜索与详情优先走 arXiv 元数据。

## 目录

- `backend`: FastAPI 后端，负责 arXiv/OpenAlex 查询、召回排序、图谱构建。
- `frontend`: React + ECharts 前端，负责搜索、列表、图谱和详情联动。
- `scripts`: 一键启动和停止开发环境的脚本。

## 快速启动（Docker）

使用 Docker Compose 一键部署前后端，无需安装 Python 或 Node.js。

### 前置条件

- [Docker](https://docs.docker.com/get-docker/)
- [Docker Compose](https://docs.docker.com/compose/install/)

### 构建并启动

```bash
# 在项目根目录执行
docker compose up -d
```

启动后访问：

- **前端页面**: http://localhost:8080
- **后端 API**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs

### 常用命令

```bash
# 查看日志
docker compose logs -f

# 查看后端日志
docker compose logs -f backend

# 查看前端日志
docker compose logs -f frontend

# 停止服务
docker compose down

# 停止并删除数据卷（会清空 SQLite 数据库和缓存）
docker compose down -v

# 重新构建镜像（代码更新后）
docker compose build
docker compose up -d
```

### 数据持久化

SQLite 数据库和 API 缓存通过 Docker 命名卷持久化：

- `scholar-data`: 存储 `scholar.db`（书签、搜索历史、会话）
- `scholar-cache`: 存储 API 请求缓存

服务停止后数据不会丢失，删除卷才会清空。

### 可选配置

后端支持通过环境变量调整行为，可在 `docker-compose.yml` 中修改：

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `SCHOLAR_PAPER_DATA_SOURCE` | `arxiv` | 数据源：`arxiv` 或 `openalex` |
| `SCHOLAR_OPENALEX_MAILTO` | 无 | OpenAlex  polite pool 邮箱（建议填写） |
| `SCHOLAR_CACHE_TTL_SECONDS` | `86400` | 缓存有效期（秒） |

### 语义搜索模型（可选）

默认镜像不包含 `sentence-transformers`，语义搜索使用 TF-IDF 余弦相似度降级方案。如需启用神经网络语义评分，编辑 `backend/Dockerfile`，取消注释相关安装命令后重新构建：

```dockerfile
RUN pip install --no-cache-dir sentence-transformers==3.0.1
```

注意：安装 PyTorch 和模型会使镜像增加约 1-2GB。

---

## 开发环境启动

Windows 下可直接在项目根目录运行：

```powershell
.\start-dev.cmd
```

脚本会自动完成这些事情：

- 检查 `python` 和 `npm` 是否可用。
- 如果 `backend/.venv` 不存在，自动创建虚拟环境。
- 如果后端依赖未安装，自动执行 `pip install -r backend/requirements.txt`。
- 如果前端依赖未安装，自动执行 `npm install`。
- 分别启动后端和前端开发窗口。

启动后默认地址：

- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000`

停止开发环境：

```powershell
.\stop-dev.cmd
```

## 手动启动

### 后端

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

默认前端会请求 `http://localhost:8000/api`。

## 数据源说明

- 默认数据源是 `arXiv`，通过 `SCHOLAR_PAPER_DATA_SOURCE=arxiv` 控制。
- 如果需要切回 OpenAlex，可将环境变量改为 `openalex`。
- 由于 arXiv 不像 OpenAlex 那样原生提供完整引文网络，这一版图谱在 arXiv 模式下会更多依赖标题、摘要、作者和分类相似度来连边。
