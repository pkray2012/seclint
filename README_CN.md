# seclint

**一条命令跑完你所有的配置审计器，把证据合并成一份 SARIF 报告。**

[![CI](https://github.com/xuange-hu/seclint/actions/workflows/ci.yml/badge.svg)](https://github.com/xuange-hu/seclint/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

`Dockerfile`、`sshd_config`、`crontab` 各自都值得一个专门的 linter，而它们各自也都已经有
了。缺的是那个把它们一起跑起来、并告诉你**哪几条结论是两个互不相干的解析器同时同意的**东西。

`seclint` 就是这层调度器：一条命令、一份报告、一个给 CI 用的退出码。

```console
$ seclint scan .
seclint 0.1.0 · 4 engines · 3 files considered · 4 matched
  dockerfile    1 files  7 findings
  container     1 files  3 findings
  sshd          1 files  6 findings
  cron          1 files  7 findings

tests/fixtures/Dockerfile
     2  E  LYR301  remote content is piped straight into a shell. ▲ [dockerfile]
     2  E  DRL008  a downloaded script is piped directly into an interpreter ▲ [container]
```

`▲` 表示**互证（corroborated）**：两个不共享任何代码、解析器和规则表的引擎，指向了同一个
字节位置。评审时先看这一行。

## 为什么不直接用 checkov / trivy

规则本身已经做得很好，缺的是最后一公里：

- 十几个单一用途的审计器，没有一条命令能全跑；
- 每家输出格式不同，无法统一卡 CI；
- 全跑就是十几个 step、十几份产物；
- AI agent 那边则是十几个 MCP server、几百个工具，无从选择。

所以 `seclint` **刻意不做规则引擎**，只做调度、合并和"agent 唯一该调的那个工具"。

## 快速开始

```bash
# 从源码直接跑，无需安装
PYTHONPATH=src:vendor python3 -m seclint scan .

# 或安装
pipx install seclint
seclint scan .
```

任何一层都没有第三方依赖：引擎是 vendor 进来的源码，SARIF 合并只用标准库。

```bash
seclint scan . --format sarif -o seclint.sarif   # 喂给 GitHub code scanning
seclint scan . --fail-on error --quiet           # CI 门禁，只看退出码
seclint scan . --only container --only sshd      # 限定引擎
seclint engines                                  # 装了哪些、各自认领什么文件
seclint doctor                                   # 每个引擎能否 import
seclint mcp                                      # stdio 上的 MCP server
```

退出码：`0` 干净，`1` 达到 `--fail-on` 级别的问题，`2` 用法错误（引擎名打错会明确报错，
而不是静默扫空）。

## 引擎

| 名称 | 包 | 认领 | 作用域 |
| --- | --- | --- | --- |
| `dockerfile` | layerlint | Dockerfile、Containerfile | 单文件 |
| `container` | docklint | Dockerfile、compose、`.dockerignore` | 整棵树 |
| `sshd` | sshdguard | `sshd_config` 及其变体 | 单文件 |
| `cron` | cronlint | `crontab`、`/etc/cron.d/*` | 单文件 |

已接入 4 个，路线见 [docs/ROADMAP.md](docs/ROADMAP.md)。新增一个引擎 = 把包复制进
`vendor/` + 在 `registry.py` 加一行，见 [docs/engines.md](docs/engines.md)。

其中 `dockerfile` 与 `container` 都读 Dockerfile，这个重叠是故意的：它让"互证"今天是真
实功能，而不是一句承诺。

## 三个关键设计

**引擎从不被 import。** 一律用 `python -m <pkg> scan …` 调起子进程，一个审计器崩溃、卡死
或乱 `sys.exit`，代价是一个文件，而不是整次扫描；同时每个引擎可以独立升级。

**合并前先重锚 URI。** `layerlint` 输出裸文件名，`docklint` 输出相对扫描目录的路径，两者
都对，也都不能直接合并。调度器用"实际传进去的路径"重写所有 URI。少了这一步，互证会静默
变成 0——`tests/test_cli.py` 里有一条测试专门盯这件事。

**去重和互证是两件事。** 同一个引擎、同规则、同文件、同行、同消息 = 一条；两个引擎落在
同一文件的同一行 = 两条，并标记 `corroborated`。把两者揉在一起，会删掉报告里最值钱的信
号。

## 它不是什么

- **不是新规则集**：规则深度属于上游引擎，`seclint` 自己不写规则。
- **不替代 trivy / checkov**：它是"把你已经信任的东西一起跑、并给一个门禁"的那一层。
- **互证需要重叠**：只有互不重叠的引擎时，它退化成一次干净的并集——有用，但不是重点。

## 许可

MIT，见 [LICENSE](LICENSE)。English: [README.md](README.md)。