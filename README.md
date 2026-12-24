# server-health-agent

> Zero-dependency server health checks with Markdown/JSON reports — built for DevOps and AI-agent workflows.

一个零依赖的服务器巡检小工具：一条命令检查 CPU 负载、内存、磁盘、Docker 容器和 systemd 失败服务，输出 Markdown 报告（给人看）或 JSON（给脚本和 AI agent 读），并用退出码表达健康等级，方便接入 cron、CI 和自动化运维流程。

## 检查项

| 检查 | 说明 | 不可用时 |
| --- | --- | --- |
| `cpu_load` | 1 分钟 load average ÷ CPU 核数，换算成百分比 | `skipped` 并注明原因 |
| `memory` | 解析 `/proc/meminfo` 的 `MemTotal` / `MemAvailable` | `skipped` |
| `disk` | `shutil.disk_usage` 检查指定路径所在文件系统 | `skipped` |
| `docker` | `docker ps` 统计运行中容器，标记 `unhealthy` | 无 Docker CLI 或 daemon 不可达时 `skipped` |
| `systemd` | `systemctl --failed` 列出失败的 unit | 无 systemd 时 `skipped` |

每项检查包含 `name`、`status`（`ok` / `warn` / `critical` / `skipped`）、`value` 和 `message`。整体状态取所有非 `skipped` 项中最差的一个。报告还附带主机名、平台、CPU 核数、运行时长和生成时间（UTC）。

## 安装

要求 Python ≥ 3.10，无第三方依赖。

```bash
git clone https://github.com/JoeJoseph0305/server-health-agent.git
cd server-health-agent
pip install .
```

不安装也可以直接在仓库根目录运行：`python -m server_health_agent`。

## 使用

```bash
# 默认 Markdown 报告，检查根分区
server-health-agent

# JSON 输出，指定磁盘路径
server-health-agent --format json --path /data

# 自定义阈值（百分比）
server-health-agent --disk-warn 70 --disk-critical 90 \
                    --mem-warn 75 --mem-critical 90 \
                    --load-warn 60 --load-critical 90

# 写入文件（例如定时巡检留档）
server-health-agent --format json --output /var/log/health-$(date +%F).json
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--format {markdown,json}` | `markdown` | 输出格式 |
| `--path` | `/` | 磁盘检查路径 |
| `--disk-warn` / `--disk-critical` | `80` / `95` | 磁盘使用率阈值 % |
| `--mem-warn` / `--mem-critical` | `80` / `95` | 内存使用率阈值 % |
| `--load-warn` / `--load-critical` | `80` / `100` | 归一化负载阈值 %（100 = 全部核满载） |
| `--output FILE` | — | 写入文件而非 stdout |

## 示例输出

```markdown
# Server Health Report

- **Overall:** ⚠️ `warn`
- **Generated at:** 2026-12-23T11:19:37+00:00
- **Hostname:** htch-runtime
- **Platform:** Linux-7.0.0-58-generic-x86_64-with-glibc2.39
- **CPUs:** 4 · **Uptime:** 0.4h · **Python:** 3.12.3

| Check | Status | Value | Message |
| --- | --- | --- | --- |
| cpu_load | ✅ ok | 12.7% (load 0.51/0.42/0.32, 4 CPUs) | 1m load is 12.7% of capacity (warn>=80%, critical>=100%) |
| memory | ⚠️ warn | 91.8% used | memory usage 91.8% (warn>=80%, critical>=95%) |
| disk | ✅ ok | 0.9% used (0.1/7.5 GiB on /) | disk usage 0.9% (warn>=80%, critical>=95%) |
| docker | ⏭️ skipped | - | docker CLI not found in PATH |
| systemd | ✅ ok | 0 failed units | no failed systemd units |
```

## 退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 全部正常（`ok`，含全部 `skipped`） |
| `1` | 存在告警（`warn`） |
| `2` | 存在严重问题（`critical`）；参数错误时也为 2（argparse 约定） |

```bash
server-health-agent --format json > health.json
case $? in
  0) echo "healthy" ;;
  1) echo "warning: check health.json" ;;
  2) echo "critical: page on-call" ;;
esac
```

## 设计说明（面向 AI agent）

- **结构化优先**：`--format json` 输出字段稳定（`overall_status`、`checks[].name/status/value/message`、`host`、`generated_at`），agent 无需解析自然语言即可决策。
- **失败即数据**：某项检查跑不了（没装 Docker、非 Linux、权限不足）不会抛异常或中断，而是返回 `status: "skipped"` 并在 `message` 里说明原因，agent 可以据此判断是环境缺失还是真故障。
- **退出码即结论**：agent 或脚本只看退出码就能分流处理（放行 / 告警 / 升级），报告正文用于留档和复盘。
- **只读、无副作用**：所有检查都是只读的，不写系统状态、不需要 root，适合让 agent 在生产机上安全执行。
- **零依赖**：只用标准库，拷到任何装有 Python 3.10+ 的机器上即可运行，避免在巡检环节引入供应链风险。

## 开发

```bash
python -m unittest discover -s tests -v
python -m compileall server_health_agent tests
```

CI 在 GitHub Actions 上对 Python 3.10 / 3.11 / 3.12 运行编译检查与全部测试。

## License

[MIT](LICENSE) © JoeJoseph0305
