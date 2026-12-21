@echo off
cd /d "%~dp0"
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller
.venv\Scripts\pyinstaller --noconfirm --windowed --name BeeSwarmMacro --collect-all rapidocr_onnxruntime --collect-binaries onnxruntime --add-data "bssmacro\natro_routes.json;bssmacro" --add-data "bssmacro\natro_fields.json;bssmacro" --add-data "bssmacro\natro_quests.json;bssmacro" --add-data "bssmacro\assets;bssmacro\assets" --collect-data sv_ttk main.py
powershell -Command "Compress-Archive -Force dist\BeeSwarmMacro\* BeeSwarmMacro.zip"
echo Built BeeSwarmMacro.zip
