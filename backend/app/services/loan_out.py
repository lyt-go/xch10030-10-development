"""外借管理领域服务。

在通用借展流程之外，落实馆际移交后的两条硬约束：
1. 外借管理依据《注销归属核定单》限制新借出——藏品已有有效核定单或已注销、
   或仍有未结交还时，新的借出申请/批准一律拒绝；非现归属单位的越权新借出拒绝。
2. 旧外借确认归还仍给现场收件人留可执行、可查回的交接凭据：
   交车上报（归还在途）→ 到场签收（待交收，生成交接凭据）→ 补签归还（关闭历史交还）。
   补签只允许原承办责任单位凭同一「原归还号」办理，旧馆虽失去保管职责，
   仍可补齐自己承办的历史交还。
"""
from __future__ import annotations

from typing import Any

from app.services import cross_module as cross
from app.services.base import BaseModuleService
from app.store import store

# 属于“新借出”的动作：受核定单与未结交还限制。
NEW_LOAN_ACTIONS = ("提交申请", "批准借出")
# 属于“归还交接”的动作：面向在途旧外借，保留现场凭据。
RETURN_ACTIONS = ("交车上报", "到场签收", "确认归还", "补签归还")
# 已结交的终态。
CLOSED = ("已归还", "补签归还")


class LoanOutService(BaseModuleService):
    MODULE = "loan_out"
    ENTITY = "借展档案"
    OPERATION_TERM = "提交申请"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "藏品编号", "当时藏品号", "借用单位", "借展项目", "借出日期", "应还日期", "经办人",
        "责任单位", "原归还号", "交接仓点", "交接凭据号", "运输任务号", "押运司机",
        "归还状态", "备注说明",
    ]
    REQUIRED_FIELDS = ["藏品编号", "借用单位", "借展项目"]
    STATUS_ORDER = ["申请中", "已批准", "已借出", "逾期未还", "归还在途", "待交收", "已归还", "补签归还"]
    ACTION_RULES = {
        "提交申请": "已批准",
        "批准借出": "已借出",
        "催还通知": "逾期未还",
        "交车上报": "归还在途",
        "到场签收": "待交收",
        "确认归还": "已归还",
        "补签归还": "补签归还",
    }
    NEGATIVE_ACTIONS = ["催还通知"]

    # ── 新借出限制 ────────────────────────────────────────────────
    def _check_new_loan(
        self, entry: dict[str, Any], operator: str | None
    ) -> str | None:
        """返回拒绝原因；None 表示放行。"""
        code = str(entry.get("藏品编号", ""))
        # 已注销藏品不得再借出。
        if cross.is_artifact_cancelled(code):
            return f"拒绝新借出：藏品 {code} 已签发注销，注销归属核定单限制一切新借出"
        # 有有效核定单（归属已转移/待注销）即限制新借出。
        cert = cross.find_cert(code)
        if cert is not None:
            return (
                f"拒绝新借出：藏品 {code} 已由《注销归属核定单》{cert.get('核定单号')} "
                f"核定归属「{cert.get('现归属单位')}」，外借管理据此限制新借出"
            )
        # 有未结交还的档案不能再放行新的借出。
        if cross.has_open_return(code):
            opens = cross.open_loans(code)
            detail = "、".join(
                f"{r.get('原归还号') or r['id']}（{r.get('status')}）" for r in opens
            )
            return f"拒绝新借出：藏品 {code} 尚有未结交还（{detail}），不能再放行新借出"
        # 越权：非现归属单位不能发起/批准新借出。
        if operator and not cross.unit_holds_attribution(operator, code):
            return (
                f"拒绝越权新借出：「{operator}」已失去藏品 {code} 的保管职责，"
                "新借出须由现归属（收藏）单位办理"
            )
        return None

    # ── 归还交接：现场凭据与历史补签 ─────────────────────────────
    def _handle_return(
        self,
        entry: dict[str, Any],
        action: str,
        operator: str | None,
    ) -> tuple[dict[str, Any] | None, str]:
        code = str(entry.get("藏品编号", ""))
        # 历史归还号在交车、签收、补签各环节保持不变，是查回与补签的唯一凭据。
        if not entry.get("原归还号"):
            entry["原归还号"] = f"GH-{code}-{entry['id']:04d}"
        return_no = str(entry["原归还号"])

        # 已结交归档的历史单据不能再走任何交接动作，保证审计轨迹不被改写。
        if entry.get("status") in CLOSED:
            return None, (
                f"原归还号 {return_no} 已结交归档（{entry.get('status')}），"
                "不能重复执行交接动作；历史单据可按当时藏品号调阅"
            )

        responsible = str(entry.get("责任单位", "")).strip()

        if action == "交车上报":
            entry["status"] = "归还在途"
            entry["归还状态"] = "归还在途"
            entry["pending"] = True
            entry["abnormal"] = False
            return entry, (
                f"司机已交车：原归还号 {return_no}，瓷瓶由外借方交运、归还在途，"
                "现场可凭该号在交接仓点签收"
            )

        if action == "到场签收":
            if not entry.get("交接仓点"):
                return None, f"原归还号 {return_no} 缺少「交接仓点」，现场收件人无法执行交收"
            entry["status"] = "待交收"
            entry["归还状态"] = "待交收"
            entry["pending"] = True
            entry["abnormal"] = False
            if not entry.get("交接凭据号"):
                entry["交接凭据号"] = f"JJ-{code}-{entry['id']:04d}"
            return entry, (
                f"现场收件人已签收：交接凭据号 {entry['交接凭据号']}，"
                f"交收仓点 {entry['交接仓点']}，待责任单位「{responsible}」补签归还"
            )

        if action in ("确认归还", "补签归还"):
            # 补签归还只允许原承办责任单位（旧馆可补齐自己承办的历史交还）。
            if operator and responsible and not cross._unit_matches(operator, responsible):
                return None, (
                    f"拒绝补签：原归还号 {return_no} 的历史交还由「{responsible}」承办，"
                    f"「{operator}」无权补签；现归属单位可发起新业务但不能代签历史单据"
                )
            if action == "补签归还" and not responsible:
                return None, f"原归还号 {return_no} 缺少责任单位，无法核对历史承办权限"
            entry["status"] = "补签归还" if action == "补签归还" else "已归还"
            entry["归还状态"] = "已归还"
            entry["pending"] = False
            entry["abnormal"] = False
            if not entry.get("交接凭据号"):
                entry["交接凭据号"] = f"JJ-{code}-{entry['id']:04d}"
            return entry, (
                f"历史交还已补签归档：原归还号 {return_no}、交接凭据号 {entry['交接凭据号']}，"
                f"责任单位「{responsible}」；可按当时藏品号 {entry.get('当时藏品号', code)} 调阅"
            )

        return None, f"动作「{action}」不属于归还交接范围"

    def _run_action(
        self, entry_id: int, action: str, operator: str | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

        # 新借出受核定单/未结交还/归属权限限制。
        if action in NEW_LOAN_ACTIONS:
            reason = self._check_new_loan(entry, operator)
            if reason:
                return None, reason

        # 归还交接走专用流程（含现场凭据与历史补签）。
        if action in RETURN_ACTIONS:
            return self._handle_return(entry, action, operator)

        # 催还通知等其余动作沿用通用流转。
        entry["status"] = target
        entry["pending"] = target not in ("已确认", self.STATUS_ORDER[-1])
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"
