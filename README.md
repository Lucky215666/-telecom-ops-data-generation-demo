# telecom-ops-data-generation-demo

通信运维异常数据生成系统 — AI 训练数据清洗与生成 Pipeline。

## 项目背景

在通信运维场景中，告警记录常存在字段缺失、格式错误、状态不一致、重复数据等问题。本项目从原始告警数据出发，自动检测异常记录，并调用大模型生成可用于 AI 运维助手训练的标准化数据集。

## 功能模块

### 1. 原始数据生成 (`make_mock_data.py`)

生成四类模拟原始数据：

| 文件 | 说明 |
|------|------|
| `raw_device_logs.txt` | 设备日志（正则解析） |
| `alarm_records.csv` | 告警记录（含多种数据质量问题） |
| `site_params.xlsx` | 站点参数台账 |
| `work_orders.csv` | 工单记录 |

### 2. 异常检测与数据生成 (`generate.py`)

#### 异常检测（七类）

- `missing_field` — 必填字段缺失
- `invalid_format` — 字段格式异常（如 IP 地址非法）
- `status_inconsistent` — 状态与恢复时间矛盾
- `duplicate_record` — 重复记录
- `site_not_found` — 站点编号无法匹配台账
- `time_abnormal` — 恢复时间早于发生时间
- `work_order_inconsistent` — 告警与工单状态不一致

#### 数据生成

将检测到的每条异常记录构造 prompt，调用 DashScope `qwen-plus` 模型生成：

- `anomaly_summary` — 80~160 字异常说明
- `suggested_action` — 可执行的处理建议
- `qa_pairs` — 2 个问答对
- `tags` — 1~3 个标签

#### 输出文件

| 文件 | 说明 |
|------|------|
| `generated_ops_dataset.jsonl` | 成功生成的训练数据 |
| `failed_ops_dataset.jsonl` | 生成失败记录 |
| `clean_alarm_records.xlsx` | 清洗后的告警数据 + 异常标记 |
| `quality_report.xlsx` | 生成质量报告（成功率、异常分布等） |

## 环境配置

```bash
pip install pandas openpyxl openai tqdm python-dotenv
```

新建 `.env` 文件：

```env
MOCK_MODE=0
MODEL_NAME=qwen-plus
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
DASHSCOPE_API_KEY=your_api_key
```

- `MOCK_MODE=1` — 使用本地 mock，不调用 API
- `MOCK_MODE=0` — 调用真实 DashScope API

## 运行

```bash
# 生成模拟原始数据
python make_mock_data.py

# 执行异常检测 + AI 数据生成
python generate.py
```

## 项目结构

```
telecom-ops-data-generation-demo/
├── make_mock_data.py      # 原始模拟数据生成
├── generate.py            # 异常检测 + LLM 数据生成 pipeline
├── .gitignore
└── README.md
```

## 依赖

- Python 3.10+
- pandas、openpyxl
- openai（DashScope API 兼容）
- tqdm
- python-dotenv