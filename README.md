\# Code Review Agent



\## 项目概述

基于 LangChain 的代码审查 Agent，支持 Python 代码的流式分析、Sandbox 安全执行和 pytest 自动验证，提供端到端审查闭环。



\## 功能

\- 实时流式输出

\- 历史对话记录

\- 自动执行 Python Sandbox \& pytest 工具

\- 可配置模型和审查维度

\- 支持模型切换（OpenAI / Kimi / 兼容 API）



\## 安装



```bash

git clone https://github.com/yourusername/code\_review\_agent.git

cd code\_review\_agent

pip install -r requirements.txt

