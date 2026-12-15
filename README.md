# 伐区调查管理系统 (Forestry Survey Management System) V1.0

## 项目概述
本系统是基于 Python 3 + PyQt6 开发的 Windows 桌面端软件，专为广西林业（田林县）伐区调查设计。系统实现了「模板导入→数据编辑→精准计算→标准化导出」的全流程闭环。

### 核心优势
1.  **精准计算**：内置杉木（田林县二元公式）、松木、桉树真实立木材积公式。
2.  **模板化操作**：预设 3 大树种调查模板，支持 Excel 一键导入。
3.  **样式复刻**：导出的 PDF 和 Excel 报表严格匹配官方《伐区调查及林木检尺登记表》等样式。
4.  **现代化 UI**：采用森林绿主题，流程清晰，适配 Windows 10/11。
5.  **离线运行**：无需网络，单文件 EXE 打包，外业随走随用。

## 功能模块
- **首页**：快速开始调查，查看最近历史。
- **数据录入**：包含小班基础信息、标准地检尺、迹地更新信息录入，支持数据实时校验。
- **计算预览**：一键计算蓄积量、出材量、出材率，并提供卡片式结果概览。
- **报表导出**：导出 PDF/Excel 格式，支持批量导出。
- **系统设置**：自定义计算公式参数，备份历史数据。

## 技术栈
- **语言**: Python 3.12
- **UI**: PyQt6
- **计算/数据**: Pandas, OpenPyXL, XlsxWriter
- **PDF 生成**: ReportLab
- **打包**: PyInstaller

## 环境配置与运行
### 1. 安装依赖
```bash
pip install -r requirements.txt
```
### 2. 运行程序
```bash
python -m src.main
```
### 3. 打包 EXE
```bash
python build_exe.py
```

## 项目结构
```
d:\Visual\项目\小鱼伐区调查计算系统\
  src\
    main.py           # 程序主入口
    core\             # 核心计算与数据处理
      calculator.py   # 林业公式计算
      data_manager.py # 模板与数据管理
      exporter.py     # 报表导出逻辑
    ui\               # 界面模块
      widgets.py      # PyQt6 窗口组件
    templates\        # 预设 Excel 模板
  data\               # 存储历史计算结果 (JSON)
  dist\reports\       # 导出的报表文件
  build_exe.py        # 打包脚本
  requirements.txt    # 依赖列表
```

## 版本更新与发布
系统内置在线更新检查：`系统设置 → 关于系统` 中的「系统更新」会读取本仓库 Releases 的最新版本，
与程序当前版本比较；若发现更高版本且已上传 `.exe` 安装包，可直接下载并调用安装程序。

发布新版本的操作步骤：
1. 修改 `src/core/updater.py` 中的 `APP_VERSION`（例如 `3.0.0` → `3.1.0`），重新打包 EXE。
2. 在 GitHub 仓库 `Releases` 页面点击 `Draft a new release`。
3. Tag 填写 `v3.1.0`（需大于客户端版本），填写更新说明（说明会显示在客户端「更新说明」区域）。
4. 上传打包好的 `.exe` 安装包作为 Release 资源，然后发布。
5. 客户端点击「检查更新」即可检测到该版本，并显示安装包大小与更新说明。

注意：仓库若尚未发布任何 Release，客户端会提示「仓库还没有发布任何版本」；只上传 ZIP 而不上传 `.exe` 时，
客户端会提示「该版本未上传 .exe 安装包」，此时可通过「打开发布页」手动下载。

## 开发者说明
- 材积公式修改请在 `src/core/calculator.py` 中调整 `load_formulas` 方法。
- PDF 报表样式在 `src/core/exporter.py` 中通过 `reportlab` 定制。
