# Patient Wristband Trajectory Tracker

## Features

- **Scan Event Parsing**: Supports CSV/JSON format admission, examination, medication, and discharge scan events
- **Temporal Graph Construction**: Builds patient in-hospital trajectory as a directed graph structure with timeline query support
- **Anomaly Detection Rule Engine**: Detects anomalies such as billing-before-execution, missing examinations, and time sequence contradictions
- **CLI Color Report**: Supports anomaly ledger visualization output
- **SQLite Ledger Database**: Persistently stores anomaly records with query and statistics support
- **FastAPI Web Interface**: Optional web interface supporting file upload and queries
- **Trajectory Visualization**: Supports ASCII/HTML/Mermaid format output

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

### CLI Usage

```bash
# Analyze scan events
python -m src.cli.main analyze data/sample_normal.csv --output-dir output/

# View anomaly ledger
python -m src.cli.main ledger --severity CRITICAL

# Export report
python -m src.cli.main export --format xlsx
```

### API Usage

```bash
uvicorn src.api.app:app --reload
```

## CLI Commands

- `analyze <file> [--output-dir]` - Analyze scan event file
- `ledger [--patient-id] [--severity] [--days]` - View anomaly ledger
- `export [--format csv|json|xlsx]` - Export report

## Anomaly Detection Rules

1. **BillingBeforeExecutionRule** - Billing before execution anomaly
2. **MissingExaminationRule** - Missing examination anomaly
3. **TimeSequenceRule** - Time sequence contradiction anomaly
4. **EventOrderRule** - Event order anomaly
5. **DuplicateEventRule** - Duplicate event anomaly
6. **GapDetectionRule** - Event interval anomaly

## Project Structure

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

## Configuration Files

Configuration files are located in the `data/` directory:
- `default_config.yaml` - Default configuration
- `api_config.yaml` - API configuration
- `alert_config.yaml` - Alert configuration

---

## Support the Author

If you find this project helpful, your support is welcome!
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Currency | Address |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |