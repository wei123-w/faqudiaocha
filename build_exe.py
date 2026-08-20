import PyInstaller.__main__
import os

# Define paths
base_dir = os.path.dirname(os.path.abspath(__file__))
main_script = os.path.join(base_dir, "src", "main.py")
assets_dir = os.path.join(base_dir, "src", "assets")
templates_dir = os.path.join(base_dir, "src", "templates")

# Arguments for PyInstaller
args = [
    main_script,
    '--name=伐区调查管理系统',
    '--onefile',
    '--noconsole',
    '--clean',
    f'--add-data={templates_dir};src/templates',
    '--hidden-import=PyQt6',
    '--hidden-import=pandas',
    '--hidden-import=reportlab',
    '--hidden-import=openpyxl',
    '--hidden-import=xlsxwriter'
]

if os.path.exists(assets_dir):
    args.append(f'--add-data={assets_dir};src/assets')

print("Starting build...")
PyInstaller.__main__.run(args)
print("Build finished. Check 'dist' folder.")
