"""注销归属核定单领域服务（馆际保管移交后的归属复核）。

馆际保管移交后缺少能核对注销经办权限的单据，本模块新增「归属复核」，
在文物登记签发注销前先核定藏品的现归属单位与原收藏单位：

- 待复核 → 归属复核 → 归属核定（有效，现归属单位据此可在文物登记签发注销）
- 复核驳回：单据作废，不能据此办理注销
- 注销已签发：文物登记完成注销后由系统回填，单据仍保持有效可查
- 归属复核只核对单据与经办单位，不替代文物登记的注销校验。
"""
from __future__ import annotations

from typing import Any

from app.services import cross_module as cross
from app.services.base import BaseModuleService
from app.store import store


class CancellationAttributionService(BaseModuleService):
    MODULE = "cancellation_attribution"
    ENTITY = "注销归属核定单"
    OPERATION_TERM = "提交复核"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "核定单号", "藏品编号", "藏品名称", "原收藏单位", "现归属单位",
        "原归还号", "交接仓点", "复核人", "复核日期", "备注说明",
    ]
    REQUIRED_FIELDS = ["核定单号", "藏品编号", "现归属单位"]
    STATUS_ORDER = ["待复核", "归属核定", "复核驳回", "注销已签发"]
    ACTION_RULES = {
        "归属复核": "归属核定",
        "复核驳回": "复核驳回",
    }
    NEGATIVE_ACTIONS = ["复核驳回"]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing
        rows = store.rows(self.MODULE)
        # 同一藏品同时只允许一张有效/在办核定单；已驳回的作废单据可重新登记。
        # 已据此注销的藏品其档案已终结，也不能再登记新的归属核定单。
        code = str(values.get("藏品编号", "")).strip()
        for row in rows:
            if str(row.get("藏品编号")) == code and row.get("status") != "复核驳回":
                return None, [
                    f"藏品 {code} 已存在核定单 {row.get('核定单号')}（{row.get('status')}），不能重复登记"
                ]
        entry: dict[str, Any] = {"id": max((int(row.get("id", 0)) for row in rows), default=0) + 1}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = "待复核"
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, []

    def _run_action(
        self, entry_id: int, action: str, operator: str | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

        if entry.get("status") not in ("待复核",):
            return None, f"核定单当前为「{entry.get('status')}」，不能重复{action}"

        if action == "归属复核":
            # 归属复核须由单据载明的现归属单位确认；待复核单据尚未生效，
            # 不能用“仅认已生效核定单”的 unit_holds_attribution，直接核对单据自身单位。
            claimed = str(entry.get("现归属单位", "")).strip()
            if operator and claimed and not cross._unit_matches(operator, claimed):
                return None, (
                    f"拒绝归属复核：「{operator}」不是藏品 {entry.get('藏品编号')} 的现归属单位，"
                    f"须由「{claimed}」复核确认"
                )
            entry["status"] = target
            entry["pending"] = False
            entry["abnormal"] = False
            return entry, (
                f"核定单 {entry.get('核定单号')} 已归属核定，现归属单位「{entry.get('现归属单位')}」"
                "可据此在文物登记签发注销"
            )

        # 复核驳回
        entry["status"] = target
        entry["pending"] = False
        entry["abnormal"] = True
        return entry, f"核定单 {entry.get('核定单号')} 已复核驳回，不能据此办理注销"
