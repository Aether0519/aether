# Aether・以太全域主脑中枢

> **Aether Global Master-Brain Hub**
>
> 个人全域主脑式 AI 智能生态系统，基于 MiMo-V2.5 大模型构建分层多智能体协同架构，用于个人生活、工作、知识体系、财富管理的全面数字化重塑与效率革命。

---

## 项目简介

本项目为个人全域主脑式 AI 智能生态系统，基于 MiMo-V2.5 大模型（深度使用 1M 超长上下文窗口）构建分层多智能体协同架构，用于个人生活、工作、知识体系、财富管理的全面数字化重塑与效率革命。

系统精简为八大核心模块，形成「顶层调度 — 知识沉淀 — 信息研判 — 生活效率 — 交互进化」完整闭环，基于 LangGraph 搭建主脑决策层-任务调度层-执行 Agent 集群三级架构，实现自动分工、依赖管理、定时任务、失败重试、7×24 小时后台常驻运行。

项目为生产级长期运行系统，日均百万级 Token 消耗，涉及超长文本推理、多 Agent 协作、向量检索、实时信息处理，月消耗预计超 15 亿 Token，深度依赖 MiMo 大模型能力。

---

## 八大核心模块

### 1. 主脑工程（全局调度 Agent）

顶层核心中枢，统筹调度所有子系统，分配任务优先级、制定长期规划、全局决策与资源分配。

### 2. 超级知识库

搭建私有向量数据库与 RAG 检索系统，沉淀个人认知、经验、笔记、学习资料，实现超长文档解析、跨周期知识关联、长期记忆检索。

### 3. 工作知识库

对岗位业务文档、工作流程、复盘总结、行业资料做结构化处理，沉淀可复用的个人工作资产。

### 4. 全域信息与财富研判系统

7×24 小时实时采集全网行业、财经、技术、政策、热点舆情，完成摘要提炼、情绪研判、趋势总结、风险预警；集成 A 股量化投研能力，实现资产监控、持仓分析、策略研判。

### 5. 个人工作流 & OKR 目标执行系统

自动化拆解长期目标、规划日程任务、重构个人工作流程，自动跟踪进度、复盘迭代，全面提升个人执行效率。

### 6. 健康与生活管理系统

统筹作息、运动、情绪、习惯记录与规划，实现个人身心状态数字化管理。

### 7. 全域超级助理

统一交互入口，承接全系统执行指令，完成写作、总结、规划、提醒、日常交互等落地工作。

### 8. 自我迭代进化闭环系统

主脑驱动全系统自动复盘运行数据、诊断问题缺陷，自主优化提示词、信息采集规则、工作流逻辑、知识库结构，实现 7×24 小时持续自我进化。

---

## 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                    Aether 主脑决策层                      │
│              MasterBrain (全局调度 Agent)                 │
├─────────────────────────────────────────────────────────┤
│                    任务调度层                             │
│           TaskScheduler + AgentRegistry                  │
├──────────┬──────────┬──────────┬──────────┬──────────────┤
│ 超级知识库 │ 工作知识库 │ 信息研判  │ OKR 工作流 │  健康管理    │
├──────────┴──────────┴──────────┴──────────┴──────────────┤
│                   执行 Agent 集群                         │
├─────────────────────────────────────────────────────────┤
│              LLM 抽象层（MiMo-V2.5 / 可换）               │
├─────────────────────────────────────────────────────────┤
│         持久化层：SQLite + ChromaDB 向量数据库              │
└─────────────────────────────────────────────────────────┘
```

---

## 技术栈

| 层级 | 技术选型 |
|------|---------|
| Agent 框架 | LangGraph |
| LLM | MiMo-V2.5（1M 超长上下文窗口） |
| 向量数据库 | ChromaDB（本地轻量，后期可迁 Milvus） |
| CLI | Typer + Rich |
| 数据模型 | Pydantic v2 |
| 持久化 | SQLite |
| 日志 | Loguru |
| HTTP | httpx |
| 定时任务 | APScheduler |
| 包管理 | uv |

---

## 快速开始

### 环境要求

- Python 3.11+
- macOS / Linux

### 安装

```bash
# 克隆项目
git clone <repo-url> ~/aether
cd ~/aether

# 安装 uv（如未安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 安装依赖
uv sync

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入 MIMO_API_KEY
```

### 运行

```bash
# 查看版本
aether --version

# 查看帮助
aether --help

# 执行任务
aether run "帮我总结一下今天的新闻"

# 进入对话模式
aether chat

# 单次问答
aether ask "什么是 RAG？"

# 知识库操作
aether kb add ./documents/notes.pdf
aether kb search "项目管理"
aether kb list

# OKR 管理
aether okr set "Q3 完成 Aether 系统 MVP"
aether okr track

# 健康记录
aether health log sleep 7.5
aether health log exercise running 30min

# 信息研判
aether info summary
aether info feed

# 工作知识库
aether work add ./work/meeting-notes.md
aether work search "需求评审"
```

---

## 项目结构

```
~/aether/
├── pyproject.toml              # 项目配置 & 依赖
├── config.yaml                 # 主配置文件
├── .env                        # 环境变量（API Key 等）
├── .env.example                # 环境变量模板
├── .gitignore
├── README.md
│
├── aether/                     # 源码
│   ├── __init__.py
│   ├── cli.py                  # CLI 入口（typer）
│   ├── config.py               # 配置管理（pydantic-settings）
│   ├── logging.py              # 日志配置（loguru）
│   │
│   ├── core/                   # 核心层
│   │   ├── llm/                #   LLM 抽象层
│   │   │   ├── base.py         #     Provider 抽象接口
│   │   │   ├── mimo.py         #     MiMo API 实现
│   │   │   └── token.py        #     Token 计数 & 消耗追踪
│   │   ├── agent/              #   Agent 基础框架
│   │   │   ├── base.py         #     基础 Agent 类
│   │   │   └── tools.py        #     工具调用 & 注册
│   │   └── graph/              #   LangGraph 封装
│   │       └── state.py        #     全局状态定义
│   │
│   ├── brain/                  # 主脑调度层
│   │   ├── master.py           #   MasterBrain 主脑 Agent
│   │   ├── scheduler.py        #   任务队列 & 调度器
│   │   └── registry.py         #   子 Agent 注册中心
│   │
│   ├── modules/                # 功能模块
│   │   ├── knowledge/          #   超级知识库（RAG）
│   │   ├── work/               #   工作知识库
│   │   ├── info/               #   全域信息研判
│   │   │   └── sources/        #     信息源适配器
│   │   ├── okr/                #   OKR 目标管理
│   │   ├── health/             #   健康管理
│   │   └── assistant/          #   全域超级助理
│   │
│   ├── evolve/                 # 自我迭代进化系统
│   │   ├── metrics.py          #   运行指标收集
│   │   ├── reviewer.py         #   自动复盘
│   │   └── optimizer.py        #   优化建议
│   │
│   └── storage/                # 持久化层
│       ├── db.py               #   SQLite 封装
│       └── vectors.py          #   ChromaDB 封装
│
├── data/                       # 运行时数据（不入 git）
│   ├── db/                     #   SQLite 数据库文件
│   ├── vectors/                #   ChromaDB 持久化目录
│   └── documents/              #   导入的文档
│
└── tests/                      # 测试
```

---

## 开发计划

- [x] **Phase 0** — 项目脚手架：目录结构、配置管理、CLI 入口、日志系统
- [ ] **Phase 1** — LLM 抽象层 + Agent 基础框架：MiMo 接入、Token 追踪、Agent 基类
- [ ] **Phase 2** — 主脑调度层：MasterBrain、任务队列、子 Agent 分发
- [ ] **Phase 3** — 超级知识库：文档加载、向量存储、RAG 检索链
- [ ] **Phase 4** — 全域超级助理：多轮对话、内置工具集、对话历史
- [ ] **Phase 5** — 全域信息研判：信息源接入、摘要提炼、定时采集
- [ ] **Phase 6** — 工作知识库：工作文档管理、流程模板、复盘存储
- [ ] **Phase 7** — OKR 工作流：目标拆解、日程规划、进度跟踪
- [ ] **Phase 8** — 健康管理：作息运动情绪记录、趋势分析
- [ ] **Phase 9** — 自我迭代：运行指标、自动复盘、优化建议
- [ ] **Phase 10** — Web UI：FastAPI 后端 + 可视化 Dashboard

```
Phase 0 ──▶ 1 ──▶ 2 ──▶ 3 ──▶ 4  （最小可用闭环，2-3 周）
                        │
                  5 ──▶ 6 ──▶ 7 ──▶ 8  （功能扩展，2-3 周）
                                        │
                                     9 ──▶ 10  （高级功能，2 周）
```

---

## 配置说明

### 环境变量（.env）

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `MIMO_API_KEY` | MiMo API 密钥 | 必填 |
| `MIMO_API_BASE` | API 地址 | `https://api.mimo.ai/v1` |
| `MIMO_MODEL` | 模型名称 | `MiMo-V2.5` |
| `AETHER_HOME` | 项目根目录 | `~/aether` |
| `AETHER_LOG_LEVEL` | 日志级别 | `INFO` |

### 主配置（config.yaml）

```yaml
llm:
  max_tokens: 4096          # 单次最大输出 Token
  temperature: 0.7           # 生成温度
  max_context_window: 1000000 # 1M 上下文窗口

knowledge:
  chunk_size: 1000           # 文档分块大小
  chunk_overlap: 200         # 分块重叠
  top_k: 5                   # RAG 检索返回条数

scheduler:
  timezone: "Asia/Shanghai"
  max_concurrent_tasks: 5    # 最大并发任务数
```

---

## License

MIT
