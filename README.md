# Aether・以太全域主脑中枢

> Aether Global Master-Brain Hub

个人全域主脑式 AI 智能生态系统，基于 MiMo-V2.5 大模型构建分层多智能体协同架构。

## 项目简介

本项目为个人全域主脑式 AI 智能生态系统，基于 MiMo-V2.5 大模型（深度使用 1M 超长上下文窗口）构建分层多智能体协同架构，用于个人生活、工作、知识体系、财富管理的全面数字化重塑与效率革命。

## 八大核心模块

| 模块 | 说明 |
|------|------|
| 主脑工程 | 顶层核心中枢，统筹调度所有子系统 |
| 超级知识库 | 私有向量数据库 + RAG 检索系统 |
| 工作知识库 | 岗位文档、流程、复盘结构化处理 |
| 全域信息研判 | 7×24 信息采集 + A 股量化投研 |
| OKR 工作流 | 目标拆解、日程规划、进度跟踪 |
| 健康管理 | 作息、运动、情绪、习惯数字化 |
| 超级助理 | 统一交互入口，承接全系统指令 |
| 自我迭代 | 自动复盘、自主优化，7×24 持续进化 |

## 技术栈

- **语言**: Python 3.11+
- **Agent 框架**: LangGraph
- **LLM**: MiMo-V2.5（1M 上下文窗口）
- **向量数据库**: ChromaDB
- **CLI**: Typer + Rich
- **持久化**: SQLite
- **日志**: Loguru

## 快速开始

```bash
# 克隆项目
git clone <repo-url> ~/aether
cd ~/aether

# 安装依赖
uv sync

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入 MIMO_API_KEY

# 运行
aether --version
aether chat
aether run "帮我查一下..."
```

## 开发计划

- [x] Phase 0: 项目脚手架
- [ ] Phase 1: LLM 抽象层 + Agent 基础框架
- [ ] Phase 2: 主脑调度层
- [ ] Phase 3: 超级知识库
- [ ] Phase 4: 全域超级助理
- [ ] Phase 5: 全域信息研判
- [ ] Phase 6: 工作知识库
- [ ] Phase 7: OKR 工作流
- [ ] Phase 8: 健康管理
- [ ] Phase 9: 自我迭代进化
- [ ] Phase 10: Web UI

## 项目结构

```
aether/
├── core/           # 核心层（LLM、Agent、LangGraph）
├── brain/          # 主脑调度层
├── modules/        # 功能模块
├── evolve/         # 自我迭代系统
└── storage/        # 持久化层
```
