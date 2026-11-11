@echo off
cd /d "%~dp0"
"C:\ProgramData\miniconda3\python.exe" lines_log.py >> lines_log.txt 2>&1
"C:\ProgramData\miniconda3\python.exe" prop_lines_log.py >> lines_log.txt 2>&1
"C:\ProgramData\miniconda3\python.exe" injuries_log.py >> lines_log.txt 2>&1
