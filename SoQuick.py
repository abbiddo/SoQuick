import csv
import keyboard
import threading
import time
import os
import sys
import ctypes
import subprocess
import requests
from packaging.version import parse
from PIL import Image
from pystray import Icon as icon, Menu as menu, MenuItem as item
from win11toast import toast

# 최종 완성
# --- Global Settings ---
MUTEX_NAME = "Global\\SoQuickTextExpanderMutex"
SHORTCUT_FILE = "short.txt"
mutex_handle = None
typed = ""
stop_flag = False

CURRENT_VERSION = "1.0.0"
LATEST_VERSION_URL = "https://gist.githubusercontent.com/abbiddo/d80d95db81152df1c12bc9767bda8a40/raw/8c27871b62a598ca08ea2400999d30f8222f7ba8/SoQuick_latest_version.txt"

last_modified_time = os.path.getmtime("short.txt") if os.path.exists("short.txt") else 0

# --- CSV 불러오기 ---
def load_shortcuts(file_path=SHORTCUT_FILE):
    shortcuts = {}
    if not os.path.exists(file_path):
        return shortcuts
    with open(file_path, encoding='utf-8-sig') as f:
        try:
            reader = csv.DictReader(f)
            for row in reader:
                if "key" in row and "text" in row:
                    shortcuts[row["key"]] = row["text"]
        except Exception:
            f.seek(0)
            for line in f:
                 parts = line.strip().split(',')
                 if len(parts) >= 2:
                      shortcuts[parts[0].strip()] = parts[1].strip()
    return shortcuts

shortcuts = load_shortcuts()

# --- 키보드 감지 ---
def on_key(event):
    global typed, stop_flag
    if stop_flag:
        return

    if event.event_type == 'down':
        if len(event.name) == 1:
            typed += event.name
        elif event.name == 'space':
            typed += ' '
        elif event.name == 'backspace':
            if typed:
                typed = typed[:-1]
            return

        for k, v in shortcuts.items():
            if typed.endswith(k):
                for _ in range(len(k)):
                    keyboard.send('backspace')
                keyboard.write(v)
                typed = ""
                break

# --- Mutex (단일 실행) 확인 ---
def check_single_instance():
    global mutex_handle
    ERROR_ALREADY_EXISTS = 183 
    mutex_handle = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        ctypes.windll.kernel32.CloseHandle(mutex_handle)
        return False
    return True

# --- 설정 파일 열기 ---
def open_shortcut_file(icon=None, item=None):
    try:
        subprocess.Popen(['start', SHORTCUT_FILE], shell=True)
    except Exception as e:
        toast("SoQuick", f"설정 파일 열기 실패: {e}", audio={'silent': True})

# --- 종료 (트레이 아이콘 종료 및 Toast 알림 포함) ---
def exit_program(icon=None, item=None):
    global stop_flag, mutex_handle
    if stop_flag:
        return

    stop_flag = True
    keyboard.unhook_all()
    
    if icon:
        icon.stop() 
        
    try:
        toast("SoQuick", "SoQuick 종료되었습니다.", audio={'silent': True})
    except Exception:
        pass 
        
    if mutex_handle:
        ctypes.windll.kernel32.ReleaseMutex(mutex_handle)
        ctypes.windll.kernel32.CloseHandle(mutex_handle)
    
    time.sleep(0.5)
    os._exit(0)

# --- 키 감시 스레드 시작 ---
def start_listener():
    keyboard.hook(on_key)
    
    while not stop_flag:
        time.sleep(1)

# --- 트레이 아이콘 설정 및 실행 ---
def setup_tray_icon():
    width = 64
    height = 64
    image = Image.new('RGB', (width, height), color = (255, 140, 0))
    
    menu_items = (
        item('SoQuick 실행중', lambda: None, enabled=False),
        item('설정 파일 열기', open_shortcut_file),
        item('종료', exit_program),
    )
    
    tray_icon = icon('SoQuick', image, 'SoQuick', menu_items)
    
    threading.Thread(target=start_listener, daemon=True).start()
    
    tray_icon.run()

def show_toast(message):
    toast("SoQuick", message, duration='short', audio={'silent': True})


# --- 업데이트 확인 ---
def check_for_updates():
    try:
        response = requests.get(LATEST_VERSION_URL, timeout=5)
        response.raise_for_status()
        latest_version = response.text.strip()
        
        if parse(CURRENT_VERSION) < parse(latest_version):
            msg = "새로운 버전이 있습니다. 업데이트 후 사용해주세요!"
            
            ctypes.windll.user32.MessageBoxW(
                0,
                msg,
                "SoQuick - 업데이트 필요",
                0x1000 | 0x00000000
            )
            
            return False 
        
        return True 
        
    except requests.exceptions.RequestException as e:
        print(f"Update check failed: {e}")
        toast("SoQuick", "업데이트 후 사용해주세요!", duration='short')
        return True

# --- short.txt 변경 감지 및 재로드 ---
def check_for_changes(file_path="short.txt", interval=1):
    global shortcuts, last_modified_time
    
    while not stop_flag:
        time.sleep(interval)
        
        if not os.path.exists(file_path):
            continue
            
        try:
            current_modified_time = os.path.getmtime(file_path)
            
            if current_modified_time > last_modified_time:
                new_shortcuts = load_shortcuts(file_path)
                
                if new_shortcuts: 
                    shortcuts = new_shortcuts
                    last_modified_time = current_modified_time
                    
                    threading.Thread(
                        target=lambda: toast("SoQuick", "단축키 목록이 갱신되었습니다.", audio={'silent': True}),
                        daemon=True
                    ).start()
                
        except Exception as e:
            pass

# --- 메인 실행 로직 ---
if __name__ == "__main__":
    if check_single_instance():
        if not check_for_updates():
            sys.exit(0)

        threading.Thread(target=check_for_changes, args=("short.txt", 1), daemon=True).start()
            
        threading.Thread(target=show_toast, args=("✅ SoQuick 실행되었습니다.",), daemon=True).start()
        setup_tray_icon()
    else:
        try:
            toast("SoQuick", "🚫 이미 SoQuick 실행중입니다.", duration='short', audio={'silent': True})
        except Exception:
            pass 
        sys.exit(0)
