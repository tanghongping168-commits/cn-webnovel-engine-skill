# CN Webnovel Engine Skill · 中文网文与长篇连载 AI 创作引擎（v4.0.0）

![License: All Rights Reserved](https://img.shields.io/badge/License-All%20Rights%20Reserved%20(Non--Open--Source)-d93025.svg) ![Agent Skill](https://img.shields.io/badge/Format-Agent%20Skill-blueviolet) ![Python](https://img.shields.io/badge/Scripts-Python%203-3776AB?logo=python) ![v4.0.0](https://img.shields.io/badge/Version-4.0.0-success)

## 一、项目定位与核心痛点

通用大模型直接写中文网文长篇时，常出现三大硬伤：人物设定前后崩塌（知情范围错乱）、伏笔回收失控、文风浓重的“AI 翻译腔/总结腔”。

**CN Webnovel Engine Skill v4.0.0** 是一套面向微型短篇至百万字长篇连载的模块化 AI 创作引擎技能包，通过结构化规则路由、连续性账本与 Python 校验脚本，把创作流程从“盲抽提示词”升级为可追踪、可审稿、可续写的工程化管线。

## 二、核心功能与技术亮点

- **全周期覆盖**：开书立项、世界观构建、人设卡、分卷大纲、黄金三章、正文续写、卡文救援、旧稿接管、扩写插章、审稿精修、去 AI 味、完本收尾及书测评估。
- **严谨的连续性与知情范围控制**：强制追踪“谁在何时知道了什么”，防止角色未卜先知或设定漂移。
- **模块化渐进加载**：将题材库、节奏结构、情绪曲线、声线控制、审稿标准拆分至 `references/` 下独立文档，按任务精准按需加载，节省上下文并提升输出稳定性。
- **配套 Python 辅助脚本（`scripts/`）**：提供章节自动备份、章节操作、字数核查及数据诊断脚本，辅助连载工程管理。

## 三、目录结构与设计思路

```text
cn-webnovel-engine-skill/
├── SKILL.md           # 技能唯一入口与任务路由中枢
├── manifest.yaml      # 技能元数据与触发描述
├── assets/            # 标准化模板（章节 / 人物 / 大纲 / 交接 / 变更记录）
├── references/        # 18 份模块化创作与审稿知识库（prose / voice / continuity / logic / review ...）
└── scripts/           # Python 自动化脚本（auto_backup / chapter_ops / check_chapter_wordcount / data_diagnosis）
```

## 四、使用与接入方式

1. 将本仓库目录挂载至支持 Agent Skills 的 AI 工具技能目录或本地项目上下文。
2. 直接使用自然语言触发，例如：
   - “帮我按这个点子立项一本仙侠长篇，先给出核心代价、世界观骨架和黄金三章大纲。”
   - “接着上一章续写，严格遵守人物知情范围，完成后做一次去 AI 味精修。”
   - “审这篇短篇，标出最先让人走神的位置，先不要直接改稿。”
3. 辅助脚本可独立通过 Python 3 运行，例如字数核查与章节备份。

## 五、效果展示

> *待补充使用示例截图（推荐补充：大纲/交接卡输出样例、审稿标注报告截图）。*

<!-- ![创作流程样例](docs/screenshots/workflow-demo.png) -->

---

## 版权与非开源声明（All Rights Reserved）

**Copyright © 2026 tanghongping168-commits. All Rights Reserved.**

本项目整体源码仅供**公开展示与个人作品集浏览**，**不构成任何形式的开源授权**。

- 未经作者书面授权，严禁任何个人或组织以任何形式对本项目原创代码、扩展模块、架构设计、文档及衍生内容进行复制、修改、商用、集成、外包交付或二次分发。
- 详情请参阅根目录 [`LICENSE`](LICENSE) 文件。
- 项目中涉及的少量第三方基础组件/字体许可归属已于 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) 中单独列明，相关第三方部分保留其原权利声明。
- 如需商业使用、技术交流或定制授权，请通过 GitHub 主页联系作者获取书面许可。
