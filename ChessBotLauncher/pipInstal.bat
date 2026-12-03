@echo off
chcp 65001 >nul
title Установка компонентов для Chess Bot
echo ===================================================
echo       УСТАНОВКА TESSERACT OCR (ДЛЯ ТАЙМЕРА)
echo ===================================================
echo.
echo Сейчас откроется браузер для скачивания Tesseract OCR.
echo ВАЖНО: При установке не меняйте путь! Он должен быть:
echo C:\Program Files\Tesseract-OCR\
echo.
pause

start https://github.com/UB-Mannheim/tesseract/wiki
echo.
echo Скачайте файл tesseract-ocr-w64-setup-....exe и установите его.
echo.
echo ===================================================
echo Если вы видите это окно, значит все библиотеки для ботов
echo уже встроены в .exe файлы, и больше ничего ставить не нужно!
echo ===================================================
pause