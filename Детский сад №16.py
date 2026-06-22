# app_gui.py
import os
import sys
import webbrowser
import threading
import time

# Добавляем текущую папку в пути
sys.path.append(os.path.dirname(__file__))

from app import app

def open_browser():
    time.sleep(2)
    webbrowser.open('http://127.0.0.1:5000')

if __name__ == '__main__':
    print("=" * 60)
    print("🏫 СИСТЕМА УЧЁТА ПИТАНИЯ В ДОУ")
    print("=" * 60)
    print("🚀 Запуск сервера...")
    
    # Открываем браузер
    threading.Thread(target=open_browser, daemon=True).start()
    
    # Запускаем сервер
    app.run(host='127.0.0.1', port=5000, debug=False)