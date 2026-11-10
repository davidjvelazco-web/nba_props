@echo off
cd /d "%~dp0"
"C:\ProgramData\miniconda3\python.exe" -m streamlit run app.py --server.headless false --browser.gatherUsageStats false
pause
