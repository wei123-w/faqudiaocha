# 数据质量检查与批量导入实施计划

**目标：** 新增只读数据质检和带字段映射、预览确认的批量表格导入，并完整保留现有导入、保存、计算和存储行为。

**架构：** 新建独立的 `DataQualityChecker` 和 `BatchImporter` 服务，分别负责问题扫描和文件解析；新建两个独立对话框承载质检报告与导入向导。数据录入页只增加两个新入口，小班管理器只增加追加方法；旧入口和既有服务方法保持原样。

**技术栈：** Python、PyQt6、pandas、openpyxl；不新增依赖。

## 全局约束

- 保持现有 `DataManager.validate_data`、`load_data_from_excel`、`load_data_from_dbf` 和所有既有按钮逻辑不变。
- 不修改计算、保存、历史记录和导出流程；质检为用户主动触发的只读报告。
- 批量导入确认后只追加数据，不调用会清空现有数据的 `fill_all_data`。
- 不改变小班数据字典结构、JSON 历史格式和现有模板文件。
- 仅处理 `.xlsx` 与 `.csv`；不增加 `.xls` 依赖。
- 保留工作区当前所有未提交改动，只在本计划列出的新文件和界面入口处增量修改。
- 不新增或运行自动化测试；本次按当前会话约束通过代码审阅检查改动边界。

---

## 文件职责

- `src/core/data_quality.py`（新增）：定义质量问题结构和只读检查规则。
- `src/core/batch_importer.py`（新增）：读取工作簿/CSV、自动建议列映射、将行转换为现有小班结构、收集解析问题。
- `src/ui/dialogs/data_quality_dialog.py`（新增）：展示当前录入数据的质检汇总和问题明细。
- `src/ui/dialogs/batch_import_dialog.py`（新增）：选择文件、选择工作表、映射字段、预览问题并确认导入。
- `src/ui/components/subcomp_manager.py`：新增 `append_all_data(items)`；保留现有 `fill_all_data` 不变。
- `src/ui/pages/data_entry_page.py`：新增“数据质检”“批量导入”按钮及新对话框调用；保留现有 Excel/DBF 处理方法不变。
- `src/ui/dialogs/__init__.py`（新增）：声明对话框包。

## 任务一：新增数据质量扫描服务

**新增文件：** `src/core/data_quality.py`

- 定义 `QualityIssue` 数据类，字段为 `severity`、`subcomp_id`、`subcomp_label`、`field`、`row_number`、`message`、`suggestion`。
- 定义 `DataQualityChecker.check(items)`，输入现有小班字典列表，返回 `QualityIssue` 列表；不改写输入数据。
- 错误级检查：小班号缺失、面积非数字/不在 `(0, 1000]`、径阶非数字/不在 `(0, 100)`、株数非整数或为负、实测胸径/树高非数字或不合理、重复小班标识。
- 提醒级检查：没有检尺记录、检尺行株数为零、可选定位字段为空、树种值不在系统常用树种范围。
- 同时兼容当前界面键（如 `小班面积(公顷)`、`径阶(cm)`、`count_used`、`samples`）与已有历史/模板别名；缺失可选别名不报错。
- 捕获单字段转换错误并生成对应问题，继续检查其他字段，不因一个坏值中断整个批次。

## 任务二：新增批量文件解析服务

**新增文件：** `src/core/batch_importer.py`

- 定义 `SourceTable(path, sheet_name, headers, rows)`、`ImportIssue(path, sheet_name, row_number, severity, field, message)`、`ImportPreview(items, issues, sources)`。
- 定义 `BatchImporter.inspect(paths)`：读取多个 `.xlsx` 的工作表和 `.csv` 表头；CSV 使用 UTF-8 BOM 优先、GBK 回退；返回 `SourceTable` 元数据和完整记录。
- 定义 `BatchImporter.suggest_mapping(headers, target_fields)`：按去空白、括号与单位别名归一后给出源列匹配建议；匹配不到的目标字段保持未映射。
- 定义 `BatchImporter.build_preview(sources, selections)`：接受基础信息表/检尺表/可选更新表的选择与目标字段到源列的映射；CSV 视为一张同时包含小班字段和检尺字段的平面表。
- 工作簿以标准工作表名自动匹配；外部工作簿允许用户分别选择基础、检尺和更新工作表；多个选中文件需有一致的表头结构，否则逐文件报告不兼容错误。
- 基础信息按小班号建立记录；检尺表按小班号关联，允许林班作为附加关联键；未匹配的检尺行成为预览错误，不静默丢弃。
- 检尺类型映射为 `用材株数`、`半用材株数`、`薪材株数` 及对应 `count_*` 字段；径阶、树高和标准地字段归一成当前 `SubcompCard.fill_data` 接受的键。
- 返回错误/提醒清单；转换失败的行不进入 `items`。

## 任务三：新增质检报告对话框

**新增文件：** `src/ui/dialogs/data_quality_dialog.py`

- 构造参数为 `items: list[dict]`。
- 对话框创建时调用 `DataQualityChecker.check(items)`，不保存、不修改、不回填数据。
- 顶部显示检查小班数、错误数和提醒数；下方表格显示级别、小班、字段、行号、问题和建议。
- 支持按错误/提醒筛选；关闭对话框仅结束查看。

## 任务四：新增导入向导对话框

**新增文件：** `src/ui/dialogs/batch_import_dialog.py`

- 对话框先选择多个 `.xlsx` / `.csv` 文件，再展示工作表和字段映射区。
- 基础信息和检尺目标字段使用下拉框选择源列，并提供自动匹配建议；更新表字段可不映射。
- 映射改变后重新调用 `build_preview`，展示可导入小班数、错误数、提醒数和最多 100 行预览。
- 错误行不允许加入；存在重复小班标识时，导入按钮弹出明确确认，用户可选择跳过重复项或取消整批。
- 取消/关闭对话框返回空列表；确认后返回标准小班数据列表；对话框不得直接修改录入页。

## 任务五：增加小班追加接口和录入页入口

**修改文件：** `src/ui/components/subcomp_manager.py`、`src/ui/pages/data_entry_page.py`

- `SubcompManager.append_all_data(items)` 对每项调用 `add_subcomp()` 并在新卡片上调用 `fill_data(item)`；空列表不操作；不清空现有小班。
- 在数据录入页标题栏新增“批量导入”和“数据质检”按钮；原“导入DBF”“导入Excel”信号连接和方法正文保持不变。
- 批量导入确认后检测导入集合与当前录入集合的重复标识，提示跳过重复项或取消，再调用追加接口。
- 数据质检按钮调用 `gather_data_from_ui()` 并打开报告对话框；不连接保存/计算信号，不自动触发校验。
- 导入成功、取消、解析失败和重复取消均不得清除或覆盖现有录入内容。

## 任务六：边界审阅

- 对照改动确认旧导入方法、`DataManager.validate_data`、保存/计算连接、`fill_all_data` 和数据字典结构未变。
- 执行 `git diff --check` 时只检查本任务涉及文件；不触碰此前已有的脏文件。
- 汇总新增入口、兼容格式和未纳入首版的格式限制。
