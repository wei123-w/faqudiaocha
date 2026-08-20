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

## 开发者说明
- 材积公式修改请在 `src/core/calculator.py` 中调整 `load_formulas` 方法。
- PDF 报表样式在 `src/core/exporter.py` 中通过 `reportlab` 定制。
