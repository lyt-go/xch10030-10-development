"""馆际移交 / 注销归属 / 外借归还 全链路验收（无第三方依赖，直接驱动领域服务）。

运行：
    WORKBENCH_DB 由本脚本指向临时库，不污染运行库。
    .venv/bin/python tests/test_custody_handover.py

覆盖需求：
- 新增注销归属核定单做归属复核，作为文物登记签发注销的经办权限单据；
- 拒绝已失去保管职责的旧馆越权注销/越权新借出，但允许其补签自己承办的历史交还；
- 有未结交还的档案不能签发有效注销，也不能放行新借出；
- 办过的外借交还可按当时藏品号、责任单位和同一原归还号调阅；
- 外借管理依据核定单限制新借出，现场收件人保留可执行、可查回的交接凭据。
"""
from __future__ import annotations

import os
import sys
import tempfile

# 必须在导入 app 之前把数据仓库指到临时文件，避免触碰真实运行库。
_TMP_DB = os.path.join(tempfile.mkdtemp(prefix="workbench-test-"), "test.sqlite3")
os.environ["WORKBENCH_DB"] = _TMP_DB
# 以脚本方式运行时把后端根目录加入导入路径。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services import SERVICES  # noqa: E402
from app.services import cross_module as cross  # noqa: E402

OLD = "省博物馆瓷器库"          # 已失去保管职责的旧馆
NEW = "市陶瓷博物馆新馆瓷器库"  # 持有效归属的新单位
CODE = "ARTI-0002"
RETURN_NO = "GH-2026-0002"

loan_service = SERVICES["loan_out"]
artifact_service = SERVICES["artifact_register"]
cert_service = SERVICES["cancellation_attribution"]

results: list[tuple[str, bool, str]] = []


def check(title: str, cond: bool, detail: str = "") -> None:
    results.append((title, bool(cond), detail))
    print(("PASS" if cond else "FAIL"), "-", title, ("| " + detail if detail else ""))


def loan_rows(code: str = CODE):
    return [r for r in cross._rows("loan_out") if r["藏品编号"] == code]


def loan_by_no(no: str):
    return next(r for r in cross._rows("loan_out") if r.get("原归还号") == no)


# 0) 初始数据
inflight = loan_by_no(RETURN_NO)
overreach = next(r for r in loan_rows() if r["id"] == 6)
check("初始：旧馆历史外借处于归还在途", inflight["status"] == "归还在途", inflight["status"])
check("初始：越权新借出申请为申请中", overreach["status"] == "申请中", overreach["status"])
cert = cross.find_cert(CODE)
check("初始：存在有效归属核定单", cert is not None and cert["status"] == "归属核定",
      cert["核定单号"] if cert else "无")

# 1) 旧馆越权注销被拒（权限拦截优先于未结交还拦截）
_, msg = artifact_service.run_action(2, "注销档案", OLD)
check("旧馆越权注销被拒绝", "越权" in msg, msg)

# 2) 新单位持有效归属，但未结交还时仍不能注销
_, msg = artifact_service.run_action(2, "注销档案", NEW)
check("有未结交还时新单位也不能注销", "未结交还" in msg, msg)

# 3) 旧馆越权新借出（提交申请/批准借出）被拒
_, msg = loan_service.run_action(overreach["id"], "提交申请", OLD)
check("旧馆越权新借出-提交申请被拒", "限制新借出" in msg or "越权" in msg, msg)
_, msg = loan_service.run_action(overreach["id"], "批准借出", OLD)
check("旧馆越权新借出-批准借出被拒", "限制新借出" in msg or "越权" in msg, msg)
check("越权申请状态保持申请中", next(r for r in loan_rows() if r["id"] == 6)["status"] == "申请中")

# 4) 现场交接：司机交车上报（幂等）→ 现场收件人到场签收生成凭据
entry, msg = loan_service.run_action(inflight["id"], "交车上报")
check("司机交车上报可执行", entry["status"] == "归还在途", msg)
entry, msg = loan_service.run_action(inflight["id"], "到场签收")
check("现场收件人到场签收生成凭据",
      entry["status"] == "待交收" and str(entry["交接凭据号"]).startswith("JJ-"), msg)
cred_no = entry["交接凭据号"]

# 5) 新单位不能代签旧馆历史交还；旧馆凭同一原归还号补签成功
_, msg = loan_service.run_action(inflight["id"], "补签归还", NEW)
check("新单位代签历史交还被拒", "无权补签" in msg, msg)
entry, msg = loan_service.run_action(inflight["id"], "补签归还", OLD)
check("旧馆凭原归还号补签历史交还成功", entry["status"] == "补签归还", msg)
check("补签后原归还号保持不变", entry["原归还号"] == RETURN_NO)
check("补签后交接凭据号保持可查回", entry["交接凭据号"] == cred_no)

# 5b) 已结交归档的历史单据不能再走任何交接动作（审计轨迹不可改写）
_, msg = loan_service.run_action(inflight["id"], "到场签收")
check("归档后重复到场签收被拒", "已结交归档" in msg, msg)
_, msg = loan_service.run_action(inflight["id"], "交车上报")
check("归档后重复交车上报被拒", "已结交归档" in msg, msg)

# 6) 无未结交还后，新单位在文物登记核对注销成功
entry, msg = artifact_service.run_action(2, "注销档案", NEW)
check("结交完成后新单位注销成功", entry is not None and entry["status"] == "注销", msg)

# 7) 核定单在同一事务回填为注销已签发
check("核定单回填注销已签发", cross.find_cert(CODE)["status"] == "注销已签发")

# 8) 注销后任何新借出都被拒
_, msg = loan_service.run_action(overreach["id"], "提交申请", NEW)
check("注销后新借出被核定单规则拒绝", "注销" in msg or "限制新借出" in msg, msg)

# 9) 历史交还按当时藏品号 + 责任单位调阅；同一原归还号查回
hist = cross.historical_return_query(collection_no=CODE, responsible_unit=OLD)
check("历史交还可按当时藏品号+责任单位调阅",
      hist["total"] >= 1 and hist["items"][0]["原归还号"] == RETURN_NO)
by_no = cross.historical_return_query(return_no=RETURN_NO)
check("同一原归还号可查回历史单据",
      by_no["total"] == 1 and by_no["items"][0]["责任单位"] == OLD)

# 10) 交接凭据含仓点与现场执行指引
cred = cross.handover_certificate(RETURN_NO)
check("交接凭据含仓点与执行指引", bool(cred["交接仓点"]) and len(cred["现场执行指引"]) == 4,
      cred["交接仓点"])

# 11) 现场交接指引：司机交收仓点 + 拦截状态
guide = cross.handover_guide(CODE, NEW)
check("交接指引给出交收仓点", guide["交接仓点"] == "市陶瓷博物馆新馆收货月台A3", guide["交接仓点"])
check("注销后指引 can_cancel 为真", guide["can_cancel"] is True, str(guide["blockers"]))
guide_old = cross.handover_guide(CODE, OLD)
check("指引识别旧馆越权拦截", any("现归属单位" in b for b in guide_old["blockers"]),
      str(guide_old["blockers"]))

# 12) 迟到的馆外仓库保管变更：待复核单据不能越权复核，现归属单位复核通过
pending = next(r for r in cross._rows("cancellation_attribution") if r["核定单号"] == "HD-2026-0006")
check("迟到保管变更为待复核", pending["status"] == "待复核", pending["核定单号"])
_, msg = cert_service.run_action(pending["id"], "归属复核", OLD)
check("旧馆不能替新馆做归属复核", "不是藏品" in msg, msg)
entry, msg = cert_service.run_action(pending["id"], "归属复核", "市考古遗址博物馆")
check("现归属单位归属复核通过", entry is not None and entry["status"] == "归属核定", msg)

# 13) 重复登记同一藏品核定单被拒
_, missing = cert_service.create_entry(
    {"核定单号": "HD-DUP", "藏品编号": CODE, "现归属单位": NEW})
check("重复核定单登记被拒", bool(missing), "、".join(missing))

# 14) 通用动作回归（其他模块不受影响）
entry, msg = artifact_service.run_action(1, "确认登记")
check("通用动作回归正常", entry is not None, msg)

failed = [t for t, ok, _ in results if not ok]
print(f"\n==== {len(results) - len(failed)}/{len(results)} passed ====")
if failed:
    print("FAILED:", failed)
    raise SystemExit(1)
print("临时库：", _TMP_DB)
