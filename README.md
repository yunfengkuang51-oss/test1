# ⚡ AI Website Generator

> 基于 **LangGraph + Kimi + ChromaDB** 的多用户智能网站生成系统

---

## 📁 项目结构

```
website-agent/
├── backend/                    # FastAPI 后端
│   ├── agents/
│   │   └── website_agent.py   # LangGraph 智能体（核心）
│   ├── api/                   # （扩展用）
│   ├── db/
│   │   └── vector_store.py    # ChromaDB 向量库管理
│   ├── utils/
│   │   └── document_loader.py # 文档加载工具
│   ├── config.py              # 配置管理
│   ├── main.py                # FastAPI 入口
│   ├── requirements.txt       # Python 依赖
│   └── .env.example           # 环境变量模板
│
├── frontend/                  # React 前端
│   ├── src/
│   │   ├── api/index.js       # 后端 API 调用
│   │   ├── App.jsx            # 主界面（4步向导）
│   │   ├── index.css          # 全局样式
│   │   └── main.jsx           # 入口
│   ├── index.html
│   ├── package.json
│   └── vite.config.js         # Vite + 代理配置
│
└── README.md
```

---

## 🚀 快速启动

### 第一步：获取 Kimi API Key

1. 访问 https://platform.moonshot.cn/
2. 注册并创建 API Key
3. 建议使用 `moonshot-v1-32k` 模型（支持长上下文）

---

### 第二步：启动后端

```bash
# 进入后端目录
cd backend

# 1. 创建虚拟环境
python -m venv venv

# Windows 激活
venv\Scripts\activate

# macOS/Linux 激活
source venv/bin/activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 配置环境变量
cp .env.example .env
# 编辑 .env，填入你的 KIMI_API_KEY

# 4. 启动服务
python main.py
```

后端启动后访问：http://localhost:8000/docs（Swagger UI）

---

### 第三步：启动前端

```bash
# 新开一个终端，进入前端目录
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端访问：http://localhost:5173

---

## 📦 依赖说明

### 后端核心依赖

| 包 | 用途 |
|---|---|
| `fastapi` | Web 框架 |
| `langchain` | LLM 编排基础 |
| `langgraph` | 有状态 Agent 工作流 |
| `langchain-openai` | 调用 Kimi（OpenAI 兼容） |
| `chromadb` | 向量数据库（本地持久化） |
| `pypdf` | PDF 文档加载 |
| `python-docx` | Word 文档加载 |
| `uvicorn` | ASGI 服务器 |

### 前端核心依赖

| 包 | 用途 |
|---|---|
| `react` | UI 框架 |
| `axios` | HTTP 请求 |
| `vite` | 构建工具 |

---

## 🏗️ 系统架构

```
用户浏览器
    │
    │ HTTP
    ▼
React 前端 (Vite, :5173)
    │
    │ /api/*  代理
    ▼
FastAPI 后端 (:8000)
    │
    ├── /api/kb/*          → 知识库管理
    │       └── ChromaDB   每用户独立 Collection
    │
    └── /api/generate      → 触发 LangGraph Agent
            │
            └── LangGraph 工作流:
                 retrieve_context  (检索 ChromaDB)
                 → plan_website    (Kimi 规划)
                 → generate_html   (Kimi 生成)
                 → generate_css    (Kimi 生成)
                 → generate_js     (Kimi 生成)
                 → assemble        (合并输出)
                 → 保存 .html 文件
                 → 返回 URL 给前端
```

---

## 🗄️ 知识库隔离设计

每个用户对应 ChromaDB 中一个独立的 Collection：

```
ChromaDB (本地持久化)
├── user_user001_kb    ← user001 的知识库
├── user_alice_kb      ← alice 的知识库
├── user_company_a_kb  ← company_a 的知识库
└── ...（最多 100 个用户完全隔离）
```

---

## 📡 API 接口列表

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/kb/upload-file` | 上传文件到知识库 |
| POST | `/api/kb/upload-text` | 上传文本到知识库 |
| GET | `/api/kb/stats/{user_id}` | 查询知识库统计 |
| DELETE | `/api/kb/{user_id}` | 清空知识库 |
| POST | `/api/generate` | 生成网站（核心） |
| GET | `/api/websites/{user_id}` | 查看历史生成记录 |
| GET | `/outputs/{filename}` | 访问/预览生成的网站 |

---

## ⚙️ 环境变量说明

```env
KIMI_API_KEY=sk-...          # Kimi API 密钥（必填）
KIMI_BASE_URL=https://api.moonshot.cn/v1
KIMI_MODEL=moonshot-v1-32k   # 模型，32k 上下文更好

CHROMA_PERSIST_DIR=./data/chroma   # ChromaDB 存储路径
UPLOAD_DIR=./data/uploads          # 上传文件路径
OUTPUT_DIR=./data/outputs          # 生成网站输出路径
```

---

## 🔧 常见问题

**Q: 生成时间很长？**
A: 正常，LangGraph 有 6 个节点，每个调用 Kimi API，总计约 30-90 秒。

**Q: ChromaDB 报错？**
A: 确保 `./data/chroma` 目录有写权限，或修改 `.env` 中的路径。

**Q: Kimi API 限速？**
A: moonshot-v1-32k 有频率限制，如遇 429 错误请稍等再试。

**Q: 前端无法访问后端？**
A: 检查 `vite.config.js` 中代理配置，确保后端在 8000 端口运行。
