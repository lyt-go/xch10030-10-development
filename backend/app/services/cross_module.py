"""跨模块数据链路服务：提供文物修复保护档案系统各业务模块之间的关联查询与分析能力。

覆盖5条主链路：
- 主修复链路: artifact_register → damage_assess → material_analysis → restore_plan → restore_process → restore_accept
- 预防性保护链路: env_monitor → pest_control → artifact_register
- 展览管理链路: exhibit_plan → loan_out → transport_record → insurance_policy
- 数字化研究链路: digitize_project → artifact_register → research_pub
- 综合管理链路: skill_training + equipment_calib + standard_reg + annual_report
"""
from __future__ import annotations

from typing import Any

from app.store import store


def _rows(module: str) -> list[dict[str, Any]]:
    return list(store.rows(module))


def _count(module: str, status: str | None = None) -> int:
    rows = _rows(module)
    if status is not None:
        return sum(1 for r in rows if r.get("status") == status)
    return len(rows)


def _count_abnormal(module: str) -> int:
    rows = _rows(module)
    return sum(1 for r in rows if r.get("abnormal"))


# ── 主修复链路 ─────────────────────────────────────────────────────


def artifact_restore_chain(artifact_id: str | None = None) -> dict[str, Any]:
    """查询某件文物的完整修复链路：登记 → 病害评估 → 材料分析 → 修复方案 → 修复实施 → 修复验收。"""
    artifacts = _rows("artifact_register")
    if artifact_id:
        artifacts = [a for a in artifacts if str(a.get("id")) == artifact_id
                     or str(a.get("藏品编号")) == artifact_id]

    result: dict[str, Any] = {"artifact_count": len(artifacts), "chains": []}

    for artifact in artifacts[:20]:  # 最多返回20个文物的链
        art_name = artifact.get("藏品名称", "")
        art_id = artifact.get("藏品编号", str(artifact.get("id", "")))
        chain: dict[str, Any] = {
            "artifact": {"id": artifact["id"], "藏品编号": art_id, "藏品名称": art_name,
                         "status": artifact.get("status")},
            "damage_assess": [],
            "material_analysis": [],
            "restore_plan": [],
            "restore_process": [],
            "restore_accept": [],
        }

        # 病害评估（通过 关联藏品 或 藏品编号 匹配）
        for row in _rows("damage_assess"):
            ref = row.get("关联藏品", "")
            if art_name in ref or art_id in ref:
                chain["damage_assess"].append({
                    "id": row["id"], "病害类型": row.get("病害类型"),
                    "病害程度": row.get("病害程度"), "status": row.get("status"),
                })

        # 材料分析（通过 分析样品 字段匹配文物名称或编号）
        for row in _rows("material_analysis"):
            sample = row.get("分析样品", "")
            if art_name in sample or art_id in sample:
                chain["material_analysis"].append({
                    "id": row["id"], "分析方法": row.get("分析方法"),
                    "成分结果": row.get("成分结果"), "status": row.get("status"),
                })

        # 修复方案
        for row in _rows("restore_plan"):
            ref = row.get("关联藏品", "")
            if art_name in ref or art_id in ref:
                chain["restore_plan"].append({
                    "id": row["id"], "修复目标": row.get("修复目标"),
                    "修复工艺": row.get("修复工艺"), "status": row.get("status"),
                })

        # 修复实施
        for row in _rows("restore_process"):
            ref = row.get("关联方案", "")
            for plan in chain["restore_plan"]:
                if str(row.get("id")) in ref or str(plan.get("id")) in ref:
                    chain["restore_process"].append({
                        "id": row["id"], "操作步骤": row.get("操作步骤"),
                        "操作效果": row.get("操作效果"), "status": row.get("status"),
                    })
                    break
            if not any(str(p.get("id")) in ref for p in chain["restore_plan"]) and (art_name in ref or art_id in ref):
                chain["restore_process"].append({
                    "id": row["id"], "操作步骤": row.get("操作步骤"),
                    "操作效果": row.get("操作效果"), "status": row.get("status"),
                })

        # 修复验收
        for row in _rows("restore_accept"):
            ref = row.get("关联方案", "")
            for plan in chain["restore_plan"]:
                if str(row.get("id")) in ref or str(plan.get("id")) in ref:
                    chain["restore_accept"].append({
                        "id": row["id"], "验收项目": row.get("验收项目"),
                        "验收结果": row.get("验收结果"), "status": row.get("status"),
                    })
                    break

        chain["summary"] = {
            "has_damage": len(chain["damage_assess"]) > 0,
            "has_analysis": len(chain["material_analysis"]) > 0,
            "has_plan": len(chain["restore_plan"]) > 0,
            "has_process": len(chain["restore_process"]) > 0,
            "has_accept": len(chain["restore_accept"]) > 0,
            "stage_count": sum(1 for k in ["damage_assess", "material_analysis", "restore_plan",
                                           "restore_process", "restore_accept"] if len(chain[k]) > 0),
        }
        result["chains"].append(chain)

    result["total_chains"] = len(result["chains"])
    return result


def restore_pipeline_status() -> dict[str, Any]:
    """修复管线全景：从登记到验收的整体统计。"""
    return {
        "artifact_register": _count("artifact_register"),
        "artifact_repairing": _count("artifact_register", "修复中"),
        "artifact_loaned": _count("artifact_register", "借出"),
        "damage_assess": _count("damage_assess"),
        "damage_pending": _count("damage_assess", "待评估"),
        "damage_done": _count("damage_assess", "已评估"),
        "material_analysis": _count("material_analysis"),
        "analysis_done": _count("material_analysis", "已完成"),
        "restore_plan": _count("restore_plan"),
        "plan_running": _count("restore_plan", "执行中"),
        "plan_done": _count("restore_plan", "已完结"),
        "restore_process": _count("restore_process"),
        "process_done": _count("restore_process", "已完成"),
        "restore_accept": _count("restore_accept"),
        "accept_pass": _count("restore_accept", "通过"),
        "accept_fix": _count("restore_accept", "需整改"),
    }


# ── 预防性保护链路 ───────────────────────────────────────────────


def preventive_protection_chain(area: str | None = None) -> dict[str, Any]:
    """预防性保护链路：环境监控 → 虫霉防治 → 对受影响文物的预警。"""
    result: dict[str, Any] = {
        "env_monitor": [],
        "pest_control": [],
        "affected_artifacts": [],
        "alerts": [],
    }

    env_rows = _rows("env_monitor")
    if area:
        env_rows = [r for r in env_rows if area in str(r.get("监测区域", ""))]
    for r in env_rows:
        result["env_monitor"].append({
            "id": r["id"], "监测区域": r.get("监测区域"),
            "温度": r.get("温度"), "湿度": r.get("湿度"),
            "光照": r.get("光照"), "status": r.get("status"),
            "abnormal": r.get("abnormal"),
        })

    pest_rows = _rows("pest_control")
    if area:
        pest_rows = [r for r in pest_rows if area in str(r.get("监测区域", ""))]
    for r in pest_rows:
        result["pest_control"].append({
            "id": r["id"], "监测区域": r.get("监测区域"),
            "虫害种类": r.get("虫害种类"), "status": r.get("status"),
            "abnormal": r.get("abnormal"),
        })

    # 分析预警：环境超标或虫霉异常的记录
    env_danger = [r for r in env_rows if r.get("status") == "超出标准"]
    pest_danger = [r for r in pest_rows if r.get("status") == "发现异常"]
    if env_danger:
        result["alerts"].append({
            "type": "环境超标",
            "count": len(env_danger),
            "regions": sorted(set(r.get("监测区域", "") for r in env_danger)),
            "advice": "建议立即调控温湿度，检查对应库房文物状态",
        })
    if pest_danger:
        result["alerts"].append({
            "type": "虫霉异常",
            "count": len(pest_danger),
            "regions": sorted(set(r.get("监测区域", "") for r in pest_danger)),
            "advice": "建议立即隔离处理，对邻近文物进行检查",
        })

    result["summary"] = {
        "env_total": len(env_rows),
        "env_abnormal": sum(1 for r in env_rows if r.get("abnormal")),
        "pest_total": len(pest_rows),
        "pest_abnormal": sum(1 for r in pest_rows if r.get("abnormal")),
        "alert_count": len(result["alerts"]),
    }
    return result


# ── 展览管理链路 ───────────────────────────────────────────────────


def exhibition_chain(exhibit_name: str | None = None) -> dict[str, Any]:
    """展览管理链路：展览筹划 → 外借 → 运输 → 保险。"""
    result: dict[str, Any] = {
        "exhibits": [],
        "chains": [],
    }

    plans = _rows("exhibit_plan")
    if exhibit_name:
        plans = [p for p in plans if exhibit_name in str(p.get("展览名称", ""))]

    for plan in plans[:20]:
        plan_name = plan.get("展览名称", "")
        chain_data: dict[str, Any] = {
            "exhibit": {"id": plan["id"], "展览名称": plan_name,
                        "展览主题": plan.get("展览主题"), "status": plan.get("status")},
            "loans": [],
            "transports": [],
            "insurances": [],
        }
        plan_id = plan["id"]

        # 外借（通过借展项目 或 名称匹配）
        for row in _rows("loan_out"):
            ref = row.get("借展项目", "")
            if plan_name in ref or str(plan_id) in ref:
                chain_data["loans"].append({
                    "id": row["id"], "藏品编号": row.get("藏品编号"),
                    "借用单位": row.get("借用单位"), "status": row.get("status"),
                })

        # 运输（通过运输任务 或 文物清单匹配）
        for row in _rows("transport_record"):
            task = row.get("运输任务", "")
            items_list = row.get("文物清单", "")
            if plan_name in task or plan_name in items_list:
                chain_data["transports"].append({
                    "id": row["id"], "运输方式": row.get("运输方式"),
                    "承运单位": row.get("承运单位"), "status": row.get("status"),
                })

        # 保险（通过关联文物 匹配外借藏品编号）
        for row in _rows("insurance_policy"):
            ref = row.get("关联文物", "")
            for loan in chain_data["loans"]:
                if loan["藏品编号"] in ref:
                    chain_data["insurances"].append({
                        "id": row["id"], "保险公司": row.get("保险公司"),
                        "保险金额": row.get("保险金额"), "status": row.get("status"),
                    })
                    break
            if not any(loan["藏品编号"] in ref for loan in chain_data["loans"]) and plan_name in ref:
                chain_data["insurances"].append({
                    "id": row["id"], "保险公司": row.get("保险公司"),
                    "保险金额": row.get("保险金额"), "status": row.get("status"),
                })

        chain_data["summary"] = {
            "loan_count": len(chain_data["loans"]),
            "transport_count": len(chain_data["transports"]),
            "insurance_count": len(chain_data["insurances"]),
            "total_linked": len(chain_data["loans"]) + len(chain_data["transports"]) + len(chain_data["insurances"]),
        }
        result["chains"].append(chain_data)

    result["total_exhibits"] = len(plans)
    result["total_chains"] = len(result["chains"])
    return result


# ── 数字化研究链路 ───────────────────────────────────────────────


def digitization_research_chain(artifact_id: str | None = None) -> dict[str, Any]:
    """数字化研究链路：数字化项目 → 文物 → 学术成果。"""
    result: dict[str, Any] = {
        "digitize_count": 0,
        "research_count": 0,
        "chains": [],
    }

    digi_rows = _rows("digitize_project")
    if artifact_id:
        digi_rows = [d for d in digi_rows if artifact_id in str(d.get("关联藏品", ""))]

    result["digitize_count"] = len(digi_rows)

    art_by_name: dict[str, dict[str, Any]] = {}
    for a in _rows("artifact_register"):
        key = a.get("藏品名称", "") or a.get("藏品编号", "")
        if key:
            art_by_name.setdefault(key, a)

    research_by_art: dict[str, list[dict[str, Any]]] = {}
    for r in _rows("research_pub"):
        ref = r.get("关联文物", "")
        for key in art_by_name:
            if key in ref:
                research_by_art.setdefault(key, []).append({
                    "id": r["id"], "成果标题": r.get("成果标题"),
                    "研究领域": r.get("研究领域"), "发表刊物": r.get("发表刊物"),
                    "status": r.get("status"),
                })
                break

    for digi in digi_rows[:20]:
        ref = digi.get("关联藏品", "")
        artifact = None
        for key, art in art_by_name.items():
            if key in ref:
                artifact = art
                break

        chain_data: dict[str, Any] = {
            "digitize": {"id": digi["id"], "采集方式": digi.get("采集方式"),
                         "数据格式": digi.get("数据格式"), "status": digi.get("status")},
            "artifact": {"id": artifact["id"] if artifact else "?", "藏品名称": artifact.get("藏品名称", ref) if artifact else ref,
                         "藏品编号": artifact.get("藏品编号", "?") if artifact else "?"} if artifact else None,
            "research": [],
        }

        # 查找关联学术成果
        if artifact:
            art_name = artifact.get("藏品名称", "")
            art_code = artifact.get("藏品编号", "")
            for r in _rows("research_pub"):
                r_ref = r.get("关联文物", "")
                if art_name in r_ref or art_code in r_ref:
                    chain_data["research"].append({
                        "id": r["id"], "成果标题": r.get("成果标题"),
                        "研究领域": r.get("研究领域"), "status": r.get("status"),
                    })

        chain_data["has_research"] = len(chain_data["research"]) > 0
        result["chains"].append(chain_data)

    result["research_count"] = len(_rows("research_pub"))
    result["total_chains"] = len(result["chains"])
    return result


# ── 综合管理链路 ──────────────────────────────────────────────────


def management_aggregate(year: str | None = None) -> dict[str, Any]:
    """综合管理看板：培训、设备校准、标准、年报的聚合统计。"""
    training = _rows("skill_training")
    equipments = _rows("equipment_calib")
    standards = _rows("standard_reg")
    reports = _rows("annual_report")
    if year:
        reports = [r for r in reports if year in str(r.get("报告年份", ""))]

    result: dict[str, Any] = {
        "skill_training": {
            "total": len(training),
            "in_progress": sum(1 for r in training if r.get("status") == "培训中"),
            "completed": sum(1 for r in training if r.get("status") == "已完成"),
            "passed": sum(1 for r in training if r.get("status") == "考核通过"),
            "need_retrain": sum(1 for r in training if r.get("status") == "需补训"),
            "abnormal": _count_abnormal("skill_training"),
            "recent": [{"id": t["id"], "培训主题": t.get("培训主题"), "培训日期": t.get("培训日期"),
                        "考核结果": t.get("考核结果")} for t in training[-3:]],
        },
        "equipment_calib": {
            "total": len(equipments),
            "qualified": sum(1 for r in equipments if r.get("status") == "合格"),
            "unqualified": sum(1 for r in equipments if r.get("status") == "不合格"),
            "pending": sum(1 for r in equipments if r.get("status") == "待校准"),
            "abnormal": _count_abnormal("equipment_calib"),
            "recent": [{"id": e["id"], "设备名称": e.get("设备名称"), "校准结果": e.get("校准结果"),
                        "校准日期": e.get("校准日期")} for e in equipments[-3:]],
        },
        "standard_reg": {
            "total": len(standards),
            "current": sum(1 for r in standards if r.get("status") == "现行"),
            "upcoming": sum(1 for r in standards if r.get("status") == "即将实施"),
            "repealed": sum(1 for r in standards if r.get("status") == "已废止"),
            "abnormal": _count_abnormal("standard_reg"),
        },
        "annual_report": {
            "total": len(reports),
            "published": sum(1 for r in reports if r.get("status") == "已发布"),
            "draft": sum(1 for r in reports if r.get("status") == "编制中"),
            "archived": sum(1 for r in reports if r.get("status") == "已存档"),
            "abnormal": _count_abnormal("annual_report"),
            "recent": [{"id": rpt["id"], "报告年份": rpt.get("报告年份"), "保护项目": rpt.get("保护项目"),
                        "取得成果": rpt.get("取得成果")} for rpt in reports[-3:]],
        },
    }

    result["summary"] = {
        "total_training": result["skill_training"]["total"],
        "total_equipment": result["equipment_calib"]["total"],
        "total_standards": result["standard_reg"]["total"],
        "total_reports": result["annual_report"]["total"],
        "total_abnormal": (result["skill_training"]["abnormal"] + result["equipment_calib"]["abnormal"]
                           + result["standard_reg"]["abnormal"] + result["annual_report"]["abnormal"]),
    }
    return result


# ── 全系统健康检查 ────────────────────────────────────────────────


def system_health_panel() -> dict[str, Any]:
    """全系统健康面板：所有模块的状态聚合。"""
    module_names = store.module_names()
    panel: dict[str, Any] = {"modules": {}, "summary": {}}
    for name in module_names:
        rows = _rows(name)
        by_status = {}
        for r in rows:
            s = r.get("status", "未知")
            by_status[s] = by_status.get(s, 0) + 1
        panel["modules"][name] = {
            "total": len(rows),
            "pending": sum(1 for r in rows if r.get("pending")),
            "abnormal": sum(1 for r in rows if r.get("abnormal")),
            "by_status": by_status,
        }
    panel["summary"] = {
        "total_modules": len(module_names),
        "total_records": sum(v["total"] for v in panel["modules"].values()),
        "total_pending": sum(v["pending"] for v in panel["modules"].values()),
        "total_abnormal": sum(v["abnormal"] for v in panel["modules"].values()),
    }
    return panel


# ── 统计数据队列（各模块可读取其他模块的业务对象）─────────────────


def cross_snapshot() -> dict[str, Any]:
    """供前端仪表板使用的全局跨模块快照。"""
    sn: dict[str, Any] = {}
    for name in store.module_names():
        rows = _rows(name)
        by_status = {}
        for r in rows:
            s = r.get("status", "")
            by_status[s] = by_status.get(s, 0) + 1
        sn[name] = {"total": len(rows), "by_status": by_status,
                     "abnormal": sum(1 for r in rows if r.get("abnormal"))}
    return sn


# ── 馆际移交 / 注销归属 / 外借归还 跨模块校验 ────────────────────────
#
# 业务背景：馆际保管移交后，注销经办权限以《注销归属核定单》为准；旧收藏单位
# 已失去保管职责，不能越权签发注销或新借出，但仍可补齐自己承办的历史交还。
# 有未结交还的藏品不能一边签发有效注销、一边放行新的借出。

CERT_MODULE = "cancellation_attribution"
# 核定单中代表“归属仍有效”的状态（复核通过已签发，或已据此完成注销）。
VALID_CERT_STATUSES = ("归属核定", "注销已签发")
# 外借记录中代表“交还尚未结交（仍有在途/未交收责任）”的状态。
# 注意：仅“申请中”的新借出申请尚未形成实际外借与交还义务，不计入未结交还。
OPEN_RETURN_STATUSES = ("已批准", "已借出", "逾期未还", "归还在途", "待交收")
# 已经结交、可供历史调阅的归还状态。
CLOSED_RETURN_STATUSES = ("已归还", "补签归还")


def find_artifact(collection_no: str) -> dict[str, Any] | None:
    """按藏品编号定位藏品档案。"""
    code = str(collection_no or "").strip()
    if not code:
        return None
    return next(
        (r for r in _rows("artifact_register") if str(r.get("藏品编号")) == code),
        None,
    )


def find_cert(collection_no: str) -> dict[str, Any] | None:
    """定位某藏品当前有效的注销归属核定单。"""
    code = str(collection_no or "").strip()
    if not code:
        return None
    return next(
        (r for r in _rows(CERT_MODULE)
         if str(r.get("藏品编号")) == code and r.get("status") in VALID_CERT_STATUSES),
        None,
    )


def has_valid_cert(collection_no: str) -> bool:
    return find_cert(collection_no) is not None


def mark_cert_cancellation_issued(collection_no: str, cancel_no: str) -> dict[str, Any] | None:
    """文物登记完成注销后，在同一事务内把核定单回填为「注销已签发」。"""
    rows = _rows(CERT_MODULE)
    target = next(
        (r for r in rows
         if str(r.get("藏品编号")) == str(collection_no)
         and r.get("status") in VALID_CERT_STATUSES),
        None,
    )
    if target is None:
        return None
    target["status"] = "注销已签发"
    target["pending"] = False
    target["注销单号"] = cancel_no
    store.write_module(CERT_MODULE, rows)
    return target


def is_artifact_cancelled(collection_no: str) -> bool:
    artifact = find_artifact(collection_no)
    return bool(artifact and artifact.get("status") == "注销")


def open_loans(collection_no: str) -> list[dict[str, Any]]:
    """该藏品尚未结交的外借/归还记录。"""
    code = str(collection_no or "").strip()
    if not code:
        return []
    return [
        r for r in _rows("loan_out")
        if str(r.get("藏品编号")) == code and r.get("status") in OPEN_RETURN_STATUSES
    ]


def has_open_return(collection_no: str) -> bool:
    return bool(open_loans(collection_no))


def loan_by_return_no(return_no: str) -> dict[str, Any] | None:
    """按原归还号定位外借交还记录（该号在补签、交收各环节保持不变）。"""
    no = str(return_no or "").strip()
    if not no:
        return None
    return next(
        (r for r in _rows("loan_out") if str(r.get("原归还号")) == no),
        None,
    )


def _unit_matches(unit: str | None, *candidates: Any) -> bool:
    """经办单位与候选单位做包含匹配，兼容空值与简称。"""
    if not unit:
        return False
    unit = unit.strip()
    return any(unit and unit in str(c or "") or (c and str(c) in unit)
               for c in candidates)


def unit_holds_attribution(unit: str | None, collection_no: str) -> bool:
    """判断某单位是否持有该藏品的有效归属（即核定单上的现归属单位）。"""
    cert = find_cert(collection_no)
    artifact = find_artifact(collection_no)
    if not unit:
        return False
    if cert and _unit_matches(unit, cert.get("现归属单位")):
        return True
    # 尚未签发核定单的藏品，以登记的收藏单位为准。
    if not cert and artifact and _unit_matches(unit, artifact.get("收藏单位")):
        return True
    return False


def historical_return_query(
    *,
    collection_no: str | None = None,
    return_no: str | None = None,
    responsible_unit: str | None = None,
) -> dict[str, Any]:
    """办过的外借交还按当时藏品号和责任单位调阅；原归还号亦可直接检索。

    只返回已经结交（已归还/补签归还）的记录，并保留当时的藏品号、责任单位、
    原归还号与交接凭据号，保证历史单据可查回、不被后续注销改写。
    """
    code = str(collection_no or "").strip()
    no = str(return_no or "").strip()
    unit = str(responsible_unit or "").strip()
    items: list[dict[str, Any]] = []
    for r in _rows("loan_out"):
        if r.get("status") not in CLOSED_RETURN_STATUSES:
            continue
        if code and str(r.get("藏品编号")) != code and str(r.get("当时藏品号")) != code:
            continue
        if no and str(r.get("原归还号")) != no:
            continue
        if unit and not _unit_matches(unit, r.get("责任单位"), r.get("借用单位")):
            continue
        items.append({
            "id": r["id"],
            "原归还号": r.get("原归还号", ""),
            "藏品编号": r.get("藏品编号", ""),
            "当时藏品号": r.get("当时藏品号", r.get("藏品编号", "")),
            "借用单位": r.get("借用单位", ""),
            "责任单位": r.get("责任单位", ""),
            "交接仓点": r.get("交接仓点", ""),
            "交接凭据号": r.get("交接凭据号", ""),
            "借展项目": r.get("借展项目", ""),
            "经办人": r.get("经办人", ""),
            "归还状态": r.get("归还状态", ""),
            "status": r.get("status", ""),
            "备注说明": r.get("备注说明", ""),
        })
    return {
        "query": {"藏品编号": code, "原归还号": no, "责任单位": unit},
        "total": len(items),
        "items": items,
    }


def handover_certificate(return_no: str) -> dict[str, Any] | None:
    """为现场收件人生成可执行、可查回的交接凭据（按原归还号）。"""
    record = loan_by_return_no(return_no)
    if record is None:
        return None
    return {
        "原归还号": record.get("原归还号", ""),
        "藏品编号": record.get("藏品编号", ""),
        "当时藏品号": record.get("当时藏品号", record.get("藏品编号", "")),
        "借用单位": record.get("借用单位", ""),
        "责任单位": record.get("责任单位", ""),
        "交接仓点": record.get("交接仓点", ""),
        "交接凭据号": record.get("交接凭据号", ""),
        "当前状态": record.get("status", ""),
        "归还状态": record.get("归还状态", ""),
        "运输任务号": record.get("运输任务号", ""),
        "押运司机": record.get("押运司机", ""),
        "现场执行指引": [
            f"核对原归还号 {record.get('原归还号', '')} 与箱内文物号",
            f"在 {record.get('交接仓点', '指定仓点')} 清点箱件并检查外包装",
            "由现场收件人签收，系统执行「到场签收」生成交接凭据",
            "责任单位凭同一原归还号执行「补签归还」完成历史交还归档",
        ],
    }


def handover_guide(
    collection_no: str,
    unit: str | None = None,
    return_no: str | None = None,
) -> dict[str, Any]:
    """给现场人员一份能执行的交接指引：瓷瓶由外借方交运后的可操作步骤。"""
    code = str(collection_no or "").strip()
    artifact = find_artifact(code)
    cert = find_cert(code)
    opens = open_loans(code)
    if return_no:
        record = loan_by_return_no(return_no)
    elif opens:
        record = opens[0]
    else:
        # 结交完成后未结交还列表已清空，回退到该藏品最近一笔带原归还号的历史单据，
        # 保证现场人员（含司机交收仓点）的指引在归档后仍可查回。
        history = [r for r in _rows("loan_out")
                   if str(r.get("藏品编号")) == code and r.get("原归还号")]
        record = history[-1] if history else None

    steps: list[dict[str, Any]] = []
    # 1) 外借方交运后，司机上报交车（运输在途）。
    steps.append({
        "step": 1, "动作": "交车上报", "执行方": "外借方/押运司机",
        "说明": "外借方交运后由司机上报已交车，外借记录进入「归还在途」，凭原归还号可全程查回。",
    })
    # 2) 现场收件人到场签收。
    steps.append({
        "step": 2, "动作": "到场签收", "执行方": "现场收件人",
        "说明": "在交接仓点核对原归还号与文物号后签收，状态转「待交收」并生成交接凭据。",
    })
    # 3) 责任单位补签归还（允许旧馆补齐自己承办的历史交还）。
    steps.append({
        "step": 3, "动作": "补签归还", "执行方": record.get("责任单位", "") if record else "历史承办单位",
        "说明": "原承办单位凭同一原归还号补签，关闭历史交还；该动作不要求其仍持有保管职责。",
    })
    # 4) 无未结交还后，现归属单位在文物登记签发注销。
    steps.append({
        "step": 4, "动作": "注销档案", "执行方": cert.get("现归属单位", "") if cert else "现归属单位",
        "说明": "仅当持有有效《注销归属核定单》且无未结交还时，方可在文物登记签发注销。",
    })

    blockers: list[str] = []
    if artifact is None:
        blockers.append(f"藏品编号 {code} 未在文物登记中找到档案")
    if cert is None:
        blockers.append("缺少有效《注销归属核定单》，注销经办权限无法核对")
    if opens:
        blockers.append(
            "存在未结交还：" + "、".join(
                f"{r.get('原归还号', '无号')}（{r.get('status')}）" for r in opens
            )
        )
    if unit and cert and not unit_holds_attribution(unit, code):
        blockers.append(f"经办单位「{unit}」不是核定单现归属单位，不能签发注销或新借出")

    return {
        "藏品编号": code,
        "藏品名称": artifact.get("藏品名称", "") if artifact else "",
        "收藏单位": artifact.get("收藏单位", "") if artifact else "",
        "原收藏单位": artifact.get("原收藏单位", "") if artifact else "",
        "核定单号": cert.get("核定单号", "") if cert else "",
        "现归属单位": cert.get("现归属单位", "") if cert else "",
        "核定单状态": cert.get("status", "") if cert else "",
        "原归还号": record.get("原归还号", "") if record else "",
        "交接仓点": record.get("交接仓点", "") if record else "",
        "交接凭据号": record.get("交接凭据号", "") if record else "",
        "has_open_return": bool(opens),
        "can_cancel": not blockers,
        "blockers": blockers,
        "steps": steps,
    }