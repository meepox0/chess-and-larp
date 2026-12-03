@echo off
chcp 65001 >nul
echo Сборка бота Chess.com...
python -m PyInstaller --noconfirm --onedir --console --add-data "pieces;pieces" --add-data "stockfish.exe;." main_chess.py
pause