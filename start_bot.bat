@echo off
cd /d "%~dp0"
start "VintedBot" /B "C:\Users\skeme\AppData\Local\Programs\Python\Python311\python.exe" -u bot.py >> bot.log 2>&1
