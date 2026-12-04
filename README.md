# 文物修复保护档案系统

文物修复师、检测分析师和保护规划师共同管理可移动文物的检测评估、修复方案和预防性保护记录，核验修复效果后按年度汇总保护成果报告。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 文物登记 | `artifact_register` | 藏品档案 | 藏品编号、藏品名称、年代 |
| 病害评估 | `damage_assess` | 评估记录 | 关联藏品、病害类型、病害程度 |
| 材料分析 | `material_analysis` | 分析报告 | 分析样品、分析方法、成分结果 |
| 修复方案 | `restore_plan` | 方案文档 | 关联藏品、修复目标、修复工艺 |
| 修复实施 | `restore_process` | 实施记录 | 关联方案、操作步骤、使用材料 |
| 修复验收 | `restore_accept` | 验收记录 | 关联方案、验收项目、验收标准 |
| 环境监控 | `env_monitor` | 环境记录 | 监测区域、温度、湿度 |
| 虫霉防治 | `pest_control` | 防治记录 | 监测区域、虫害种类、霉变程度 |
| 展览筹划 | `exhibit_plan` | 展览项目 | 展览名称、展览主题、借展文物 |
| 外借管理 | `loan_out` | 借展档案 | 藏品编号、借用单位、责任单位、原归还号、交接仓点、交接凭据号、归还状态 |
| 注销归属核定 | `cancellation_attribution` | 注销归属核定单 | 核定单号、藏品编号、原收藏单位、现归属单位、复核人 |
| 运输记录 | `transport_record` | 运输档案 | 运输任务、文物清单、运输方式 |
| 保险管理 | `insurance_policy` | 保单档案 | 关联文物、保险公司、保险金额 |
| 数字化项目 | `digitize_project` | 采集任务 | 关联藏品、采集方式、分辨率 |
| 技艺培训 | `skill_training` | 培训记录 | 培训主题、培训对象、培训讲师 |
| 学术成果 | `research_pub` | 研究成果 | 成果标题、研究领域、作者 |
| 年度报告 | `annual_report` | 保护年报 | 报告年份、保护项目、完成数量 |
| 设备校准 | `equipment_calib` | 计量档案 | 设备名称、设备型号、校准参数 |
| 标准管理 | `standard_reg` | 标准文献 | 标准编号、标准名称、发布机构 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
- 动作接口可选上送 `operator`（经办单位），馆际移交后据此核对注销/外借/归还的经办权限。

## 馆际移交与注销归属

馆际保管移交后，注销经办权限以《注销归属核定单》为准（`cancellation_attribution`）：

- 文物登记的「注销档案」必须先有有效核定单，且无未结交还的外借；已失去保管职责的
  旧馆越权注销会被拒绝，仅核定单上的现归属单位可签发，注销后核定单同事务回填
  「注销已签发」。
- 外借管理依据核定单限制新借出：已有有效核定单或已注销、或仍有未结交还时，
  「提交申请/批准借出」一律拒绝；非现归属单位的越权新借出拒绝。
- 旧馆主持的历史外借仍可补齐：`交车上报（归还在途）→ 到场签收（待交收，生成交接凭据）
  → 补签归还`。补签只允许原承办责任单位凭同一「原归还号」办理，全程该号不变、可查回。
- 现场交接与历史调阅走跨模块接口：
  - `GET /api/cross/handover-guide?collection_no=&unit=&return_no=` 现场可执行交接指引与拦截原因
  - `GET /api/cross/handover-certificate?return_no=` 按原归还号出具可执行、可查回的交接凭据
  - `GET /api/cross/historical-returns?collection_no=&return_no=&responsible_unit=` 按当时藏品号/责任单位调阅已归档交还

## 验收测试

```bash
cd backend
.venv/bin/python tests/test_custody_handover.py
```

测试使用独立临时库（`WORKBENCH_DB` 指向系统临时目录），不污染运行库，覆盖上述全部规则。
