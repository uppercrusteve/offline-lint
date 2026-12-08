# 上游

## cathrynlavery/diagram-design

- 仓库: https://github.com/cathrynlavery/diagram-design
- 许可: MIT（`gh api repos/cathrynlavery/diagram-design` 返回 `license.spdx_id = MIT`，核对于 2026-12-09）
- 借鉴了什么: 把禁令直接写进 README、不留裁量的做法（它的原话是 `No shadows / No Mermaid`）。
  `O101`（Mermaid 块）与 `O102`（外部渲染器链接）就是从这句拆出来的两条机器规则。
- 没借鉴: 52 类图的做法、阴影与配色细则、自包含 HTML+SVG 的生成方式。
- 是否搬代码: 否。

## nightshift 流水线的既有约束

- 位置: 本机夜班仓库的 `README.md`「硬规则」第 3 条「产出物里只出现相对路径」，以及 `lib/verify.py` 里的
  `BANNED = re.compile(r"[A-Za-z]:\\?(?:codingspace|Users)")`。不是外部仓库，属于自家先例。
- 借鉴了什么: 只借判定口径（哪些前缀算本机路径），并把它的范围从 README 扩到整棵树与脚本。
- 是否搬代码: 概念相同，正则独立重写。

## 与同批产物的分工

- `verify.py`（自家脚本，不开源）只在一批候选的 README 上查一次，且只认 `codingspace`/`Users` 两个字面量。
- `offline-lint` 是通用的：任意目录、四类规则、含脚本与外部渲染器，还带基线分期。
- `verbatim`（同批）管引用真假，`offline-lint` 管外部依赖，两者不交叉。

## 命名与避让

与已装的 huashu-design、archify 无重名。不依赖任何外部渲染器——本仓库自己的文档全是不带图的纯文本。
