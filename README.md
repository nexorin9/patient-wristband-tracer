# 患者腕带动线图谱追踪器

## 功能特性

- **扫码事件解析**：支持 CSV/JSON 格式的入院、检查、发药、出院扫码事件
- **时序图谱构建**：将患者院内动线构建为有向图结构，支持时间线查询
- **异常检测规则引擎**：检测先计费后执行、检查缺失、时间序矛盾等异常
- **CLI 彩色报表**：支持异常台账可视化输出
- **SQLite 台账数据库**：持久化存储异常记录，支持查询统计
- **FastAPI Web 接口**：可选 Web 接口，支持上传文件和查询
- **动线可视化**：支持 ASCII/HTML/Mermaid 格式输出

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

### CLI 使用

```bash
# 分析扫码事件
python -m src.cli.main analyze data/sample_normal.csv --output-dir output/

# 查看异常台账
python -m src.cli.main ledger --severity CRITICAL

# 导出报表
python -m src.cli.main export --format xlsx
```

### API 使用

```bash
uvicorn src.api.app:app --reload
```

## CLI 命令

- `analyze <file> [--output-dir]` - 分析扫码事件文件
- `ledger [--patient-id] [--severity] [--days]` - 查看异常台账
- `export [--format csv|json|xlsx]` - 导出报表

## 异常检测规则

1. **BillingBeforeExecutionRule** - 先计费后执行异常
2. **MissingExaminationRule** - 检查缺失异常
3. **TimeSequenceRule** - 时间序矛盾异常
4. **EventOrderRule** - 事件顺序异常
5. **DuplicateEventRule** - 重复事件异常
6. **GapDetectionRule** - 事件间隔异常

## 项目结构

```
patient-wristband-tracer/
├── README.md
├── requirements.txt
├── .gitignore
├── buymeacoffee.png
├── data/
│   └── sample_*.csv
├── templates/
└── src/
    ├── cli/
    ├── data/
    ├── graph/
    ├── rules/
    ├── db/
    ├── api/
    ├── alerts/
    ├── visualize/
    ├── reports/
    └── config/
```

## 配置文件

配置文件位于 `data/` 目录：
- `default_config.yaml` - 默认配置
- `api_config.yaml` - API 配置
- `alert_config.yaml` - 告警配置

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
