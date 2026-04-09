# Scholar Graph MVP

类似 Connected Papers 的论文搜索、相关论文召回和交互式图谱展示原型。
当前默认论文数据源为 `arXiv API`，搜索与详情优先走 arXiv 元数据。

## 目录

- `backend`: FastAPI 后端，负责 arXiv/OpenAlex 查询、召回排序、图谱构建。
- `frontend`: React + ECharts 前端，负责搜索、列表、图谱和详情联动。
- `scripts`: 一键启动和停止开发环境的脚本。

## 一键开发启动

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
