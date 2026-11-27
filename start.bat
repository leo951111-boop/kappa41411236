@echo off
chcp 65001 >nul
echo ============================================
echo   VoxLingo (聲譯競學) 啟動中...
echo ============================================
if not exist ".venv\Scripts\python.exe" (
  echo [1/2] 首次啟動：建立 Python 虛擬環境並安裝套件...
  python -m venv .venv
  .\.venv\Scripts\pip.exe install -r requirements.txt
)
echo [2/2] 啟動伺服器 http://localhost:8787
start "" "http://localhost:8787"
.\.venv\Scripts\python.exe app.py
pause
