# 本地工具与工作区

运行环境为 Python 3.9+ 标准库。示例均从技能目录启动，把“书目录”和文件名换成实际路径。文件 UTF-8，含空格的路径加双引号。命令行展示 JSON，观察结果不给文学评分。命令出错看 error 或退出码。没有 Python 时用 [手工记录](../assets/handoff.md)，不声称运行过程序。

## 管理一本书

一书一目录。用文本方式写在正文存稿，或使用版本库管理当前采用稿。版本库不会把工作稿改成定稿。使用库时以库内采用序列为准，原始文件和导出的副本均不自动同步。已有旧书先复制备份，在新目录 init 后 import 旧章目录。导入只认从 1 连续编号的第N章.md 或 .txt，单一整书先在副本按正文标题分章并核对首尾，缺章或重号不猜。只有显式 Markdown 标题或独占起始章名才当标题。若正文首行以相同形式开头，在前面加独立的章标题。

以下命令按需选择。示例中的编号须替换为实际回执。

```text
python -X utf8 scripts/story.py 书目录 init
python -X utf8 scripts/story.py 书目录 import 旧书/正文存稿
python -X utf8 scripts/story.py 书目录 context --term 阿青 --last 2 --chars 240
python -X utf8 scripts/story.py 书目录 find 存根 --limit 8
python -X utf8 scripts/story.py 书目录 stage 第01章.md --meta 变化.json --title 收据
python -X utf8 scripts/story.py 书目录 show --rev 1
python -X utf8 scripts/story.py 书目录 impact 1
python -X utf8 scripts/story.py 书目录 accept 1
python -X utf8 scripts/story.py 书目录 status
python -X utf8 scripts/story.py 书目录 show --chapter 1
python -X utf8 scripts/story.py 书目录 check
```

- stage 产生候选版本 candidate，不动正式记录。接受前看本章在拟采用顺序中的位置、后文数量和旧依赖。--before 2 插到第二章之前，--replace 2 替换第二章。其它采用或回退完成后，旧候选须按当前序列重建。正文和变化一起定版。accept 采用时以该候选保存的正文为准，不重新读取磁盘文件。改过工作稿就重新 stage。
- impact 只读预演当前候选采用后对全书最新状态的影响。from 和 to 分列旧值、新值，空值表示该侧没有有效记录。stale 是失效引用，open_before、open_after 是前后未结线索，unlinked_next 提醒额外阅读紧邻的下一版正文，即使双方没填引用。被更晚记录覆盖的历史状态另查 show。若替换旧章导致未预料的状态消失，先检查是否漏交变化。
- 变化由写作者据最终正文提取，使用 [变化示例](../assets/change.json) 的键。每个状态是名称对应“判断、原文精确短语”的二元数组，短语必须在正文里。可省略未变化的键。summary 是短摘要。depends 填明确引用的前章号，如 [1,3]。脚本在入库时把章号转成当时的版本号，保存后不靠章号猜。未提供变化时不会自动抽取事实。可用替换方式给导入的章节补记录，从前到后依次办理。
- fact 事实、person 人物、power 资源、hook 线索、time 时间、relation 关系、emotion 情绪、knows 知情、reader 披露、method 应对方式。相同类别同名键以当前采用顺序最后一条为准，值后附章号、版本、证据。撤销某条状态写清失效及证据。线索名称不变，状态以“回收”或“放弃”开头时退出未结表。另行核实是否真有兑现。
- context 默认每类近六项、至多十二条未结线索和最近章尾。--term 按名或判断筛选。status 看全量，find 在已采用正文中找原词、章、版本和行号。check 查 SQLite 完整性及当前版本正文摘要校验，列待审章、未结问题与失效依赖。并不理解剧情。修旧章后须核对受影响引用，按新事实重提下游版本。插章不会自动改正文中的数字、回指和章外提纲，先检查再导出。

失效的显式依赖逐级传播。例如第三章依赖第二章，第二章依赖已换版的第一章，则第二、三章都从当前状态和可续写的末段中排除。此时先查 status，按顺序用 show 读取待核章节，再替换受影响的版本。context 的 needs_recheck 为真时不要直接跳过这一章续写。find 供人工追溯，仍会找到待核原文。context 只展示最近八条未决问题，其余用 status 查看。变化 JSON 中不允许重名键。

## 复检、版本与恢复

```text
python -X utf8 scripts/story.py 书目录 issue 1 1 "第4段，阿青还不知道是谁写的"
python -X utf8 scripts/story.py 书目录 resolve 1 2 1 "复核新稿第4段，已改成怀疑"
python -X utf8 scripts/story.py 书目录 review 1 2 "自审，已核对知情范围"
python -X utf8 scripts/story.py 书目录 prefer 阿青叙述 "只在她的视角保留短促自问"
python -X utf8 scripts/story.py 书目录 forget 阿青叙述 "后段人物态度已改变"
python -X utf8 scripts/story.py 书目录 history --log
python -X utf8 scripts/story.py 书目录 history --versions
python -X utf8 scripts/story.py 书目录 history
python -X utf8 scripts/story.py 书目录 backup
python -X utf8 scripts/story.py 书目录 restore 2
python -X utf8 scripts/story.py 书目录 export 全书.txt --format txt
```

issue、resolve、review 前两项依次为当前章号、当前版本号，resolve 再传未结问题的 log 编号，最后填证据。复核销项只认原版本或沿它替换的新稿，插章后用当前显示章号。review 仅登记真实复核。

history 默认列采用快照，另两种模式列反馈日志或所有候选。restore 填快照号，重新采用旧序列并留历史。偏好与问题日志属于全书，不随正文回退。若已撤下的版本不再是当前任一章或其前身，可以用 `retire 5 "撤下插章，矛盾已不适用"` 归档问题 5。日后切回旧分支要回看日志，重新登记仍适用的问题。

backup 在版本备份下生成完整 SQLite 副本。恢复备份到新工作区时先关闭写入，在新目录的技能配置下把副本命名为 novel-v4.sqlite3，再 init 和 check，原书不动。外部提纲、设定和文本工作稿需另行备份。

export 只输出采用序列，支持 txt、md、json、csv，不覆盖已有文件。--final 额外要求无待审、未结问题、失效依赖及开放线索。有意开放的结尾记录理由后普通导出。库只保证事务内写入；不代替异盘备份。

## 原版九个入口

从技能根目录用 python -X utf8 执行下面脚本。--help 可查参数。

| 命令 | 范围 |
|---|---|
| scripts/init_workspace.py 书目录 | 初始化目录和库，保留原配置 |
| scripts/auto_backup.py 书目录 12 | 备份文件稿第十二章、对应纲和设定，库另用 backup |
| scripts/export.py 正文存稿 --format csv | 收数字编号的章节文件。只输出工作稿，不检查库进度 |
| scripts/check_chapter_wordcount.py 章.md 2000 3000 | 去空白字符、汉字两种口径。可用 --all 目录 或 --platform qidian 等原版经验区间 |
| scripts/zhuque_heuristic_check.py 章.md --json | 仅统计表面现象及行列，不推测检测结果 |
| scripts/opening_predict.py 目录 --window 300 | 取至多三段开头、末段和复读问题。支持单独一行“分章”或 Markdown 标题“# 第1章”，否则按文件分。窗口是取样长度 |
| scripts/chapter_ops.py --gen 8 --out 计划.md | 生成作战表。用 --check 计划.md 查序号、重复回报和收尾、线索及可选 --low 与 --high |
| scripts/viral_novel_audit.py --file 章.md --kind prose | 可换 --batch-dir 目录。chapter、opening、prose、brief、blurb、outline、ledger、hitrate 八类检查视角。--ledger 附台账，--protagonist 查姓名首次出现位置，--chapter-index 标记章号 |
| scripts/data_diagnosis.py --input 本期.md --baseline 上期.md | 每行“指标名：值”。原单位保留。仅比较同单位数字，比例写 %。万字和十万字分列。缺失及不识别的项单列。baseline 可省略 |

扫描行号从 1 起，列号基于去首尾空白后的行。角色姓名匹配不等于登场，中文双引号字符占比不等于对白比例。文本扫描不支持同义理解。历史平台键 tomato、qidian、jjwxc、qimao、zhihu、douban、feilu、zongheng、generic 仅供复现旧版长度建议。回报分布依据作战表中的显式标注，不能识别所有语义。追更率、完读率、收益等未指定周期的字段按原名保留，不默认算作七日或十万字口径。CSV 现额外含正文，旧版仅有目录，分享前先确认内容范围。
