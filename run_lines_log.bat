@echo off
cd /d "%~dp0"
"C:\ProgramData\miniconda3\python.exe" lines_log.py >> lines_log.txt 2>&1
