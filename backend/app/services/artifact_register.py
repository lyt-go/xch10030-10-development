"""文物登记领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

馆际保管移交后，注销经办权限以《注销归属核定单》为准：
- 必须存在与藏品匹配的有效核定单（归属核定/注销已签发）；
- 存在未结交还的外借时不能签发有效注销；
- 已失去保管职责的旧收藏单位越权注销必须拒绝，仅核定单现归属单位可签发。
"""
from __future__ import annotations

from typing import Any

from app.services import cross_module as cross
from app.services.base import BaseModuleService
from app.store import store


class ArtifactRegisterService(BaseModuleService):
    MODULE = "artifact_register"
    ENTITY = "藏品档案"
    OPERATION_TERM = "确认登记"
    ACTION_HOLD = None
    LIST_FIELDS = ["藏品编号", "藏品名称", "年代", "质地", "尺寸", "级别", "收藏单位",
                   "原收藏单位", "备注说明"]
    REQUIRED_FIELDS = ["藏品编号", "藏品名称", "年代"]
    STATUS_ORDER = ["待登记", "已登记", "借出", "修复中", "注销"]
    ACTION_RULES = {"确认登记": "已登记", "借出登记": "借出", "送修标记": "修复中", "注销档案": "注销"}
    NEGATIVE_ACTIONS = []

    def _run_action(
        self, entry_id: int, action: str, operator: str | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

        if action == "注销档案":
            code = str(entry.get("藏品编号", ""))
            if entry.get("status") == "注销":
                return None, f"藏品 {code} 已签发注销，不能重复注销"
            cert = cross.find_cert(code)
            # 1) 缺少可核对注销经办权限的单据。
            if cert is None:
                return None, (
                    "拒绝注销：缺少有效的《注销归属核定单》，无法核对注销经办权限；"
                    "请先在注销归属核定模块完成归属复核并签发核定单"
                )
            # 2) 已失去保管职责的旧馆越权注销必须拒绝（优先于业务拦截，明确权限边界）。
            if operator and not cross.unit_holds_attribution(operator, code):
                return None, (
                    f"拒绝越权注销：「{operator}」已不是藏品 {code} 的现归属单位，"
                    f"注销须由现归属单位「{cert.get('现归属单位')}」签发"
                )
            # 3) 有未结交还的档案不能签发有效注销（现归属单位也须先结清历史交还）。
            if cross.has_open_return(code):
                opens = cross.open_loans(code)
                detail = "、".join(
                    f"{r.get('原归还号') or r['id']}（{r.get('status')}）" for r in opens
                )
                return None, f"拒绝注销：藏品 {code} 尚有未结交还（{detail}），不能签发有效注销"
            # 通过校验：藏品注销，并在同一事务内把核定单推进到「注销已签发」、回填注销号。
            entry["status"] = target
            entry["pending"] = False
            entry["abnormal"] = False
            cancel_no = f"ZX-{code}"
            entry["注销核定单号"] = cert.get("核定单号", "")
            entry["注销单号"] = cancel_no
            cross.mark_cert_cancellation_issued(code, cancel_no)
            return entry, (
                f"藏品档案已注销：凭核定单 {cert.get('核定单号')} 由「{cert.get('现归属单位')}」签发"
            )

        # 其余动作沿用通用流转。
        entry["status"] = target
        entry["pending"] = target not in ("已确认", self.STATUS_ORDER[-1])
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        return entry, f"{self.ENTITY}已{action}"
