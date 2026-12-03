@echo off
echo Сборка бота Lichess...
python -m PyInstaller --noconfirm --onedir --console --add-data "pieces;pieces" --add-data "stockfish.exe;." main_lichess.py
pause