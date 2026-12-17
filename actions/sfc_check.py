import subprocess

def action(log_signal):
    log_signal.emit("Выполнение проверки системы с помощью DISM /ScanHealth...\n")
    try:
        subprocess.run(["DISM", "/Online", "/Cleanup-Image", "/ScanHealth"], check=True, shell=True)
        log_signal.emit("DISM /ScanHealth выполнен успешно.\n")
    except Exception as e:
        log_signal.emit(f"Ошибка DISM /ScanHealth: {e}\n")

    log_signal.emit("Выполнение восстановления с помощью DISM /RestoreHealth...\n")
    try:
        subprocess.run(["DISM", "/Online", "/Cleanup-Image", "/RestoreHealth"], check=True, shell=True)
        log_signal.emit("DISM /RestoreHealth выполнен успешно.\n")
    except Exception as e:
        log_signal.emit(f"Ошибка DISM /RestoreHealth: {e}\n")

    log_signal.emit("Запуск проверки системы (sfc /scannow)...\n")
    try:
        subprocess.run(["sfc", "/scannow"], check=True, shell=True)
        log_signal.emit("Проверка системы завершена.\n")
    except Exception as e:
        log_signal.emit(f"Ошибка проверки системы: {e}\n")
