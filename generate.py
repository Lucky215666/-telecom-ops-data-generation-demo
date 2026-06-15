import json
import os
import re
import time
from typing import Any, Dict, List, Tuple

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from tqdm import tqdm


load_dotenv()

MODEL_NAME = os.getenv("MODEL_NAME", "qwen-plus")
MOCK_MODE = os.getenv("MOCK_MODE", "1") == "1"
PROMPT_VERSION = "ops_v1"

ALLOWED_ANOMALY_TYPES = {
    "missing_field",
    "invalid_format",
    "status_inconsistent",
    "duplicate_record",
    "site_not_found",
    "time_abnormal",
    "work_order_inconsistent",
}


def clean_str(value: Any) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_site_code(value: Any) -> str:
    text = clean_str(value).upper()
    text = text.replace(" ", "-")
    return text


def normalize_severity(value: Any) -> str:
    text = clean_str(value).lower()

    severity_map = {
        "严重": "critical",
        "一级告警": "critical",
        "critical": "critical",
        "重要": "major",
        "major": "major",
        "一般": "minor",
        "minor": "minor",
        "warning": "warning",
        "info": "info",
    }

    return severity_map.get(text, "unknown")


def normalize_status(value: Any) -> str:
    text = clean_str(value).lower()

    status_map = {
        "active": "active",
        "未恢复": "active",
        "cleared": "cleared",
        "已恢复": "cleared",
        "关闭": "cleared",
        "processing": "processing",
        "处理中": "processing",
    }

    return status_map.get(text, "unknown")


def is_valid_ip(ip: str) -> bool:
    ip = clean_str(ip)
    parts = ip.split(".")
    if len(parts) != 4:
        return False
    try:
        return all(0 <= int(part) <= 255 for part in parts)
    except ValueError:
        return False


def parse_device_logs(path: str) -> pd.DataFrame:
    pattern = re.compile(
        r"(?P<log_time>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) "
        r"site=(?P<site_code>\S+) "
        r"device=(?P<device_name>\S+) "
        r"ip=(?P<device_ip>\S+) "
        r"level=(?P<level>\S+) "
        r"code=(?P<event_code>\S+) "
        r"msg=(?P<message>.+)"
    )

    rows = []
    failed_rows = []

    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            match = pattern.search(line)
            if match:
                item = match.groupdict()
                item["line_no"] = line_no
                rows.append(item)
            else:
                failed_rows.append({"line_no": line_no, "raw_line": line})

    log_df = pd.DataFrame(rows)
    failed_df = pd.DataFrame(failed_rows)

    with pd.ExcelWriter("parsed_device_logs.xlsx", engine="openpyxl") as writer:
        log_df.to_excel(writer, index=False, sheet_name="parsed_logs")
        failed_df.to_excel(writer, index=False, sheet_name="failed_parse")

    return log_df


def load_and_clean_data() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    log_df = parse_device_logs("raw_device_logs.txt")
    alarm_df = pd.read_csv("alarm_records.csv")
    site_df = pd.read_excel("site_params.xlsx")
    work_df = pd.read_csv("work_orders.csv")

    alarm_df["site_code_std"] = alarm_df["site_code"].apply(normalize_site_code)
    alarm_df["severity_std"] = alarm_df["severity"].apply(normalize_severity)
    alarm_df["status_std"] = alarm_df["status"].apply(normalize_status)

    alarm_df["first_time_dt"] = pd.to_datetime(alarm_df["first_time"], errors="coerce")
    alarm_df["clear_time_dt"] = pd.to_datetime(alarm_df["clear_time"], errors="coerce")
    alarm_df["device_ip_valid"] = alarm_df["device_ip"].apply(is_valid_ip)

    site_df["site_code_std"] = site_df["site_code"].apply(normalize_site_code)
    work_df["ticket_id"] = work_df["ticket_id"].apply(clean_str)
    work_df["order_status"] = work_df["order_status"].apply(clean_str)
    work_df["finish_time_dt"] = pd.to_datetime(work_df["finish_time"], errors="coerce")

    return log_df, alarm_df, site_df, work_df


def detect_anomalies(alarm_df: pd.DataFrame, site_df: pd.DataFrame, work_df: pd.DataFrame) -> pd.DataFrame:
    df = alarm_df.copy()

    site_codes = set(site_df["site_code_std"].dropna().tolist())
    df["site_exists"] = df["site_code_std"].apply(lambda x: x in site_codes if x else False)

    dedup_keys = ["site_code_std", "device_ip", "alarm_code", "first_time_dt"]
    df["is_duplicate"] = df.duplicated(subset=dedup_keys, keep=False)

    df["missing_required"] = df.apply(
        lambda row: any(
            not clean_str(row.get(col))
            for col in ["site_code", "device_ip", "alarm_code", "first_time", "severity", "status"]
        ),
        axis=1,
    )

    df["status_inconsistent"] = (
        ((df["status_std"] == "cleared") & (df["clear_time_dt"].isna()))
        | ((df["status_std"] == "active") & (df["clear_time_dt"].notna()))
    )

    df["time_abnormal"] = (
        df["clear_time_dt"].notna()
        & df["first_time_dt"].notna()
        & (df["clear_time_dt"] < df["first_time_dt"])
    )

    df = df.merge(
        work_df[["ticket_id", "order_status", "finish_time_dt"]],
        on="ticket_id",
        how="left",
    )

    df["work_order_inconsistent"] = (
        (df["ticket_id"].apply(clean_str) != "")
        & (df["order_status"].isna() | (df["order_status"] == ""))
    ) | (
        (df["order_status"] == "done")
        & (df["status_std"] == "active")
    )

    anomaly_rows = []

    for _, row in df.iterrows():
        anomaly_types = []

        if row["missing_required"]:
            anomaly_types.append("missing_field")
        if not row["device_ip_valid"]:
            anomaly_types.append("invalid_format")
        if row["status_inconsistent"]:
            anomaly_types.append("status_inconsistent")
        if row["time_abnormal"]:
            anomaly_types.append("time_abnormal")
        if row["is_duplicate"]:
            anomaly_types.append("duplicate_record")
        if not row["site_exists"]:
            anomaly_types.append("site_not_found")
        if row["work_order_inconsistent"]:
            anomaly_types.append("work_order_inconsistent")

        if anomaly_types:
            item = row.to_dict()
            item["anomaly_types"] = anomaly_types
            item["primary_anomaly_type"] = anomaly_types[0]
            item["anomaly_count"] = len(anomaly_types)
            anomaly_rows.append(item)

    anomaly_df = pd.DataFrame(anomaly_rows)

    with pd.ExcelWriter("clean_alarm_records.xlsx", engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="clean_data")
        anomaly_df.to_excel(writer, index=False, sheet_name="anomaly_records")

        if not anomaly_df.empty:
            distribution = (
                anomaly_df.explode("anomaly_types")
                .groupby("anomaly_types")
                .size()
                .reset_index(name="count")
            )
        else:
            distribution = pd.DataFrame(columns=["anomaly_types", "count"])

        distribution.to_excel(writer, index=False, sheet_name="anomaly_distribution")

    return anomaly_df


def build_prompt(row: Dict[str, Any]) -> str:
    anomaly_types = row.get("anomaly_types", [])
    if isinstance(anomaly_types, list):
        anomaly_types_text = "、".join(anomaly_types)
    else:
        anomaly_types_text = str(anomaly_types)

    return f"""
你是一个通信运维数据质检助手。请基于下面这条告警异常记录，生成可用于 AI 运维助手训练的数据。

要求：
1. anomaly_summary：用 80 到 160 字说明该记录的问题。
2. suggested_action：给出可执行的处理建议。
3. qa_pairs：生成 2 个问答对，答案必须基于记录中的异常信息。
4. tags：生成 1 到 3 个标签。
5. 只输出 JSON，不要输出 Markdown，不要输出解释。
6. 不要输出真实人员姓名或敏感信息。

告警编号：{clean_str(row.get("alarm_id"))}
站点编码：{clean_str(row.get("site_code_std"))}
设备名称：{clean_str(row.get("device_name"))}
设备 IP：{clean_str(row.get("device_ip"))}
告警编码：{clean_str(row.get("alarm_code"))}
告警名称：{clean_str(row.get("alarm_name"))}
标准化告警级别：{clean_str(row.get("severity_std"))}
告警发生时间：{clean_str(row.get("first_time"))}
告警恢复时间：{clean_str(row.get("clear_time"))}
标准化状态：{clean_str(row.get("status_std"))}
工单编号：{clean_str(row.get("ticket_id"))}
工单状态：{clean_str(row.get("order_status"))}
识别出的异常类型：{anomaly_types_text}

请严格输出如下 JSON：
{{
  "sample_id": "ops_{clean_str(row.get("alarm_id"))}",
  "alarm_id": "{clean_str(row.get("alarm_id"))}",
  "site_code": "{clean_str(row.get("site_code_std"))}",
  "anomaly_type": "{clean_str(row.get("primary_anomaly_type"))}",
  "anomaly_summary": "...",
  "suggested_action": "...",
  "qa_pairs": [
    {{"question": "...", "answer": "..."}},
    {{"question": "...", "answer": "..."}}
  ],
  "tags": ["...", "..."]
}}
""".strip()


def get_client() -> OpenAI:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    base_url = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")

    if not api_key:
        raise ValueError("缺少 DASHSCOPE_API_KEY，请检查 .env 文件。")

    return OpenAI(api_key=api_key, base_url=base_url)


def mock_generate(row: Dict[str, Any]) -> str:
    alarm_id = clean_str(row.get("alarm_id"))
    site_code = clean_str(row.get("site_code_std"))
    anomaly_type = clean_str(row.get("primary_anomaly_type"))

    anomaly_map = {
        "missing_field": "该告警记录存在必填字段缺失，可能影响后续告警关联、状态判断和统计汇总。",
        "invalid_format": "该告警记录存在字段格式异常，例如设备 IP、时间或站点编码格式不符合规范。",
        "status_inconsistent": "该告警记录存在状态不一致问题，例如状态与恢复时间字段之间存在矛盾。",
        "duplicate_record": "该告警记录疑似重复，可能与同站点、同设备、同告警编码和同发生时间的记录重复。",
        "site_not_found": "该告警记录中的站点编号无法在站点参数表中匹配，可能存在站点编码错误或台账缺失。",
        "time_abnormal": "该告警记录存在时间异常，例如恢复时间早于告警发生时间。",
        "work_order_inconsistent": "该告警记录与工单状态存在不一致，可能需要核对工单系统和告警平台数据。",
    }

    result = {
        "sample_id": f"ops_{alarm_id}",
        "alarm_id": alarm_id,
        "site_code": site_code,
        "anomaly_type": anomaly_type,
        "anomaly_summary": anomaly_map.get(anomaly_type, "该告警记录存在数据质量问题，需要进一步核查。"),
        "suggested_action": "建议核对原始告警平台、站点参数台账和工单处理记录，确认字段口径后修正异常数据，并将处理结果记录到异常清单中。",
        "qa_pairs": [
            {
                "question": "这条告警记录存在哪类异常？",
                "answer": f"该记录的主要异常类型是 {anomaly_type}。"
            },
            {
                "question": "应该如何处理这条异常记录？",
                "answer": "应核对原始告警、站点台账和工单记录，确认真实状态后修正字段。"
            },
        ],
        "tags": ["通信运维", "数据质检", anomaly_type],
    }

    return json.dumps(result, ensure_ascii=False)


def call_model(prompt: str, row: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    if MOCK_MODE:
        return mock_generate(row), {"mock": True}

    client = get_client()

    completion = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": "你是一个严谨的通信运维数据生成助手，只输出合法 JSON。",
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=0.2,
        max_tokens=1000,
    )

    text = completion.choices[0].message.content
    usage = completion.usage.model_dump() if completion.usage else {}
    return text, usage


def extract_json(text: str) -> Dict[str, Any]:
    if not text:
        raise ValueError("模型输出为空")

    text = text.strip()
    text = re.sub(r"^```json", "", text)
    text = re.sub(r"^```", "", text)
    text = re.sub(r"```$", "", text)
    text = text.strip()

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1 or end <= start:
        raise ValueError("未找到合法 JSON 对象")

    return json.loads(text[start:end + 1])


def validate_generated_record(record: Dict[str, Any]) -> List[str]:
    errors = []

    required_fields = [
        "sample_id",
        "alarm_id",
        "site_code",
        "anomaly_type",
        "anomaly_summary",
        "suggested_action",
        "qa_pairs",
        "tags",
    ]

    for field in required_fields:
        if field not in record:
            errors.append(f"字段缺失:{field}")

    if errors:
        return errors

    if record["anomaly_type"] not in ALLOWED_ANOMALY_TYPES:
        errors.append(f"异常类型非法:{record['anomaly_type']}")

    if not isinstance(record["anomaly_summary"], str) or not record["anomaly_summary"].strip():
        errors.append("anomaly_summary为空")
    elif len(record["anomaly_summary"]) < 30 or len(record["anomaly_summary"]) > 220:
        errors.append(f"anomaly_summary长度异常:{len(record['anomaly_summary'])}")

    if not isinstance(record["suggested_action"], str) or not record["suggested_action"].strip():
        errors.append("suggested_action为空")

    if not isinstance(record["qa_pairs"], list):
        errors.append("qa_pairs不是列表")
    elif len(record["qa_pairs"]) != 2:
        errors.append(f"qa_pairs数量异常:{len(record['qa_pairs'])}")
    else:
        for idx, qa in enumerate(record["qa_pairs"]):
            if not isinstance(qa, dict):
                errors.append(f"qa_pairs[{idx}]不是对象")
                continue
            if not qa.get("question"):
                errors.append(f"qa_pairs[{idx}].question为空")
            if not qa.get("answer"):
                errors.append(f"qa_pairs[{idx}].answer为空")

    if not isinstance(record["tags"], list):
        errors.append("tags不是列表")
    elif not (1 <= len(record["tags"]) <= 3):
        errors.append(f"tags数量异常:{len(record['tags'])}")

    return errors


def write_jsonl(path: str, rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_quality_report(
    success_rows: List[Dict[str, Any]],
    failed_rows: List[Dict[str, Any]],
    error_rows: List[Dict[str, Any]],
) -> None:
    total = len(success_rows) + len(failed_rows)

    summary_df = pd.DataFrame([
        {"metric": "total_records", "value": total},
        {"metric": "success_records", "value": len(success_rows)},
        {"metric": "failed_records", "value": len(failed_rows)},
        {"metric": "success_rate", "value": round(len(success_rows) / total, 4) if total else 0},
        {"metric": "model", "value": MODEL_NAME},
        {"metric": "prompt_version", "value": PROMPT_VERSION},
        {"metric": "mock_mode", "value": MOCK_MODE},
    ])

    success_df = pd.DataFrame(success_rows)
    failed_df = pd.DataFrame(failed_rows)
    error_df = pd.DataFrame(error_rows)

    if success_rows:
        anomaly_distribution = (
            success_df.groupby("anomaly_type")
            .size()
            .reset_index(name="count")
        )
    else:
        anomaly_distribution = pd.DataFrame(columns=["anomaly_type", "count"])

    with pd.ExcelWriter("quality_report.xlsx", engine="openpyxl") as writer:
        summary_df.to_excel(writer, index=False, sheet_name="summary")
        anomaly_distribution.to_excel(writer, index=False, sheet_name="anomaly_distribution")
        success_df.to_excel(writer, index=False, sheet_name="generated_samples")
        failed_df.to_excel(writer, index=False, sheet_name="failed_samples")
        error_df.to_excel(writer, index=False, sheet_name="error_details")


def main() -> None:
    _, alarm_df, site_df, work_df = load_and_clean_data()
    anomaly_df = detect_anomalies(alarm_df, site_df, work_df)

    if anomaly_df.empty:
        print("没有检测到异常记录，任务结束。")
        return

    success_rows = []
    failed_rows = []
    error_rows = []

    for _, item in tqdm(anomaly_df.iterrows(), total=len(anomaly_df), desc="生成运维异常数据"):
        row = item.to_dict()
        prompt = build_prompt(row)

        max_attempts = 2

        for attempt in range(1, max_attempts + 1):
            try:
                start = time.time()
                raw_text, usage = call_model(prompt, row)
                elapsed_seconds = round(time.time() - start, 3)

                record = extract_json(raw_text)
                errors = validate_generated_record(record)

                if errors:
                    for error in errors:
                        error_rows.append({
                            "alarm_id": clean_str(row.get("alarm_id")),
                            "attempt": attempt,
                            "error": error,
                            "raw_output": raw_text,
                        })

                    if attempt < max_attempts:
                        continue

                    failed_rows.append({
                        "alarm_id": clean_str(row.get("alarm_id")),
                        "error_type": "quality_check_failed",
                        "error_message": ";".join(errors),
                        "raw_output": raw_text,
                    })
                else:
                    record["model"] = MODEL_NAME
                    record["prompt_version"] = PROMPT_VERSION
                    record["elapsed_seconds"] = elapsed_seconds
                    record["usage"] = usage
                    success_rows.append(record)

                break

            except Exception as e:
                if attempt < max_attempts:
                    continue

                failed_rows.append({
                    "alarm_id": clean_str(row.get("alarm_id")),
                    "error_type": "exception",
                    "error_message": str(e),
                })

    write_jsonl("generated_ops_dataset.jsonl", success_rows)
    write_jsonl("failed_ops_dataset.jsonl", failed_rows)
    build_quality_report(success_rows, failed_rows, error_rows)

    print("任务完成")
    print(f"异常输入记录数：{len(anomaly_df)}")
    print(f"生成成功数：{len(success_rows)}")
    print(f"生成失败数：{len(failed_rows)}")
    print("输出文件：generated_ops_dataset.jsonl")
    print("失败文件：failed_ops_dataset.jsonl")
    print("清洗文件：clean_alarm_records.xlsx")
    print("质检报告：quality_report.xlsx")


if __name__ == "__main__":
    main()