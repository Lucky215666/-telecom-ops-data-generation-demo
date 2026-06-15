import pandas as pd


def make_device_logs():
    logs = [
        "2024-08-12 02:13:11 site=CQ-YB-001 device=OLT-01 ip=10.23.14.8 level=WARNING code=LINK_DOWN msg=上联端口链路中断",
        "2024-08-12 02:15:42 site=CQ-YB-001 device=OLT-01 ip=10.23.14.8 level=INFO code=LINK_RECOVER msg=上联端口链路恢复",
        "2024-08-12 03:22:05 site=CQ-YB-017 device=SW-03 ip=10.23.18.11 level=ERROR code=POWER_ABNORMAL msg=设备电源异常",
        "2024-08-12 04:18:21 site=CQ-YB-002 device=OLT-02 ip=10.23.14.9 level=WARNING code=TEMP_HIGH msg=设备温度过高",
        "2024-08-12 05:10:00 site=CQ-YB-999 device=SW-99 ip=10.23.99.99 level=ERROR code=DEVICE_OFFLINE msg=设备离线",
    ]

    with open("raw_device_logs.txt", "w", encoding="utf-8") as f:
        for line in logs:
            f.write(line + "\n")


def make_alarm_records():
    rows = [
        {
            "alarm_id": "A202408120001",
            "site_code": " cq-yb-001 ",
            "device_name": "OLT-01",
            "device_ip": "10.23.14.8",
            "alarm_code": "LINK_DOWN",
            "alarm_name": "链路中断",
            "severity": "major",
            "first_time": "2024/8/12 02:13",
            "clear_time": "2024/8/12 02:15",
            "status": "cleared",
            "ticket_id": "TK20240812001",
        },
        {
            "alarm_id": "A202408120002",
            "site_code": "CQ-YB-017",
            "device_name": "SW-03",
            "device_ip": "10.23.18.11",
            "alarm_code": "POWER_ABNORMAL",
            "alarm_name": "电源异常",
            "severity": "严重",
            "first_time": "2024-08-12 03:22:05",
            "clear_time": "",
            "status": "已恢复",
            "ticket_id": "TK20240812002",
        },
        {
            "alarm_id": "A202408120003",
            "site_code": "CQ-YB-002",
            "device_name": "OLT-02",
            "device_ip": "10.23.14.9",
            "alarm_code": "TEMP_HIGH",
            "alarm_name": "设备温度过高",
            "severity": "一般",
            "first_time": "2024.08.12 04:18",
            "clear_time": "",
            "status": "active",
            "ticket_id": "",
        },
        {
            "alarm_id": "A202408120004",
            "site_code": "CQ-YB-999",
            "device_name": "SW-99",
            "device_ip": "10.23.99.99",
            "alarm_code": "DEVICE_OFFLINE",
            "alarm_name": "设备离线",
            "severity": "CRITICAL",
            "first_time": "2024-08-12 05:10:00",
            "clear_time": "",
            "status": "active",
            "ticket_id": "TK20240812004",
        },
        {
            "alarm_id": "A202408120005",
            "site_code": "CQ-YB-003",
            "device_name": "SW-04",
            "device_ip": "999.23.18.11",
            "alarm_code": "PORT_ERROR",
            "alarm_name": "端口异常",
            "severity": "major",
            "first_time": "2024-08-12 06:20:00",
            "clear_time": "2024-08-12 06:10:00",
            "status": "cleared",
            "ticket_id": "TK20240812005",
        },
        {
            "alarm_id": "A202408120006",
            "site_code": "",
            "device_name": "OLT-05",
            "device_ip": "10.23.20.5",
            "alarm_code": "LINK_DOWN",
            "alarm_name": "链路中断",
            "severity": "major",
            "first_time": "2024-08-12 07:30:00",
            "clear_time": "",
            "status": "active",
            "ticket_id": "",
        },
        {
            "alarm_id": "A202408120007",
            "site_code": "CQ-YB-001",
            "device_name": "OLT-01",
            "device_ip": "10.23.14.8",
            "alarm_code": "LINK_DOWN",
            "alarm_name": "链路中断",
            "severity": "major",
            "first_time": "2024/8/12 02:13",
            "clear_time": "2024/8/12 02:15",
            "status": "cleared",
            "ticket_id": "TK20240812001",
        },
    ]

    pd.DataFrame(rows).to_csv("alarm_records.csv", index=False, encoding="utf-8-sig")


def make_site_params():
    rows = [
        {
            "site_code": "CQ-YB-001",
            "site_name": "渝北一号站",
            "district": "渝北区",
            "vendor": "VendorA",
            "device_type": "OLT",
            "device_ip": "10.23.14.8",
            "longitude": 106.50,
            "latitude": 29.60,
            "maintainer": "维护组A",
        },
        {
            "site_code": "CQ-YB-002",
            "site_name": "渝北二号站",
            "district": "渝北区",
            "vendor": "VendorB",
            "device_type": "OLT",
            "device_ip": "10.23.14.9",
            "longitude": 106.51,
            "latitude": 29.61,
            "maintainer": "维护组B",
        },
        {
            "site_code": "CQ-YB-003",
            "site_name": "渝北三号站",
            "district": "渝北区",
            "vendor": "VendorC",
            "device_type": "SW",
            "device_ip": "10.23.18.12",
            "longitude": 106.52,
            "latitude": 29.62,
            "maintainer": "维护组C",
        },
        {
            "site_code": "CQ-YB-017",
            "site_name": "渝北十七号站",
            "district": "渝北区",
            "vendor": "VendorA",
            "device_type": "SW",
            "device_ip": "10.23.18.11",
            "longitude": 106.53,
            "latitude": 29.63,
            "maintainer": "维护组A",
        },
    ]

    pd.DataFrame(rows).to_excel("site_params.xlsx", index=False)


def make_work_orders():
    rows = [
        {
            "ticket_id": "TK20240812001",
            "alarm_id": "A202408120001",
            "handler": "engineer_01",
            "order_status": "done",
            "finish_time": "2024-08-12 02:20:00",
        },
        {
            "ticket_id": "TK20240812002",
            "alarm_id": "A202408120002",
            "handler": "engineer_02",
            "order_status": "done",
            "finish_time": "2024-08-12 03:40:00",
        },
        {
            "ticket_id": "TK20240812004",
            "alarm_id": "A202408120004",
            "handler": "engineer_03",
            "order_status": "processing",
            "finish_time": "",
        },
        {
            "ticket_id": "TK20240812005",
            "alarm_id": "A202408120005",
            "handler": "engineer_04",
            "order_status": "done",
            "finish_time": "2024-08-12 06:30:00",
        },
    ]

    pd.DataFrame(rows).to_csv("work_orders.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    make_device_logs()
    make_alarm_records()
    make_site_params()
    make_work_orders()
    print("模拟原始数据已生成：raw_device_logs.txt / alarm_records.csv / site_params.xlsx / work_orders.csv")