@echo off
setlocal enabledelayedexpansion

:: Устанавливаем пути
set PROJECT_DIR=D:\nutrition_system
set DB_PATH=%PROJECT_DIR%\instance\nutrition.db
set BACKUP_DIR=%PROJECT_DIR%\backups

:: Создаем папку для бэкапов, если её нет
if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%"

:: Получаем дату и время для имени файла
for /f "tokens=2 delims==" %%a in ('wmic os get localdatetime /value') do set datetime=%%a
set DATE_TIME=%datetime:~0,4%-%datetime:~4,2%-%datetime:~6,2%_%datetime:~8,2%-%datetime:~10,2%

:: Имя файла бэкапа
set BACKUP_FILE=%BACKUP_DIR%\nutrition_%DATE_TIME%.db

:: Копируем базу данных
copy "%DB_PATH%" "%BACKUP_FILE%"

:: Удаляем старые бэкапы (старше 7 дней)
forfiles /p "%BACKUP_DIR%" /m "nutrition_*.db" /d -7 /c "cmd /c del @path"

echo Резервное копирование завершено: %BACKUP_FILE%