# offline-lint

「自包含」在 README 里是形容词，在别人机器上是运气。
Mermaid 块要靠 mermaid.ink 才出图、脚本里 curl 内网地址、路径写死成 `D:/…`——
作者本机一切正常，换台机器就只剩一屏灰字。这工具把这些查成退出码。

## 做什么

扫一棵目录树，只报四件事，命中即给证据（文件:行 + 原文片段）：

| 码 | 级别 | 抓什么 |
|---|---|---|
| `O101` | error | Markdown 里的 Mermaid 图块，换渲染器就走样 |
| `O102` | error | 外部渲染器链接：mermaid.ink、kroki、plantuml.com、mermaid.live、quickchart、excalidraw、diagrams.net 等 |
| `O103` | warn | 脚本里的网络调用：curl、wget、requests、httpx、fetch、axios、Invoke-WebRequest，以及裸 URL |
| `O104` | warn | 疑似本机绝对路径：盘符路径、`/Users` `/home` `/opt` `/mnt` 开头 |

`O101`/`O102` 算错误，因为它们是「打开就残缺」；`O103`/`O104` 算告警，因为离线场景未必都需要。
跳过 `.git`、`node_modules`、`__pycache__`、`dist` 等，单文件超过 1MB 不看，路径一律输出相对值。

**基线**是这套东西的可用性关键：老仓库一上来必然满屏命中，直接拦人就是逼人 `--force`。
所以 `--update-baseline` 把当前命中按「规则+文件+片段」的指纹和**出现次数**冻结进
`.offline-lint.baseline.json`，此后只有**新增**才拦人。同一片段出现两次只冻一条，第三次照样报。

## 怎么跑

只要 Python 3.10+，无第三方依赖。在仓库里跑：

```bash
python -m unittest discover -s . -t .        # 22 个测试
python -m offlinelint .                      # 扫当前目录
python -m offlinelint . --update-baseline    # 冻结现有欠账（只在一开始做）
python -m offlinelint . --strict --json      # 告警也算失败，出 JSON 给 CI
```

从别处调用就带上路径：`PYTHONPATH=离线工具目录 python -m offlinelint 目标目录`。

退出码：`0` 干净或只剩基线内的，`1` 有新增错误（`--strict` 下新增告警也算），`2` 参数错。
`--baseline` 可换基线文件位置。CI 里就一行：`python -m offlinelint . --strict || exit 1`。

已知边界，先说在前面：

- 只看扩展名白名单（`.md` `.html` `.py` `.sh` `.js` 等），白名单外一律跳过，猜错就是漏报
- 裸 URL 也会算进 `O103`，所以文档里正常的外链会被顺带报成告警，靠基线或 `--strict` 之外的默认值消化
- 正则，不理解语法。判断字符串里出现 `curl` 也算——测试文件里的 fixture 成片命中就是这个原因，本项目自己也是这么被冻的
- Mermaid 只认围栏开在行首的写法，行内 `` `mermaid` `` 不算
- 文档里**提到**渲染器域名（比如本文这张表）也会算 `O102`，本仓库自己就是靠基线冻住这 10 条的

## 上游

见 [upstream.md](upstream.md)。`O101`/`O102` 出自 cathrynlavery/diagram-design 把「No Mermaid」写进 README 的做法，
`O104` 出自夜班流水线自己的「产出里不出现本机路径」约束。

## 许可

本项目 MIT，见 [LICENSE](LICENSE)。借鉴的上游是 MIT，**没有搬代码**，全部重写。

## 原创

上游把禁令写成一句人话，靠作者自觉；这里往前走到**可执行 + 可分期**：
四条规则机器执行、证据落到行号、历史欠账按指纹计数冻结，新欠账必定失败。
一句话：上游只有一句「No Mermaid」，我们让它变成 CI 里的一条退出码，并且老仓库也不会一上来就红。
