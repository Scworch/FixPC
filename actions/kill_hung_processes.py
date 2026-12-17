import psutil

def action(log_signal):
    log_signal.emit("Поиск зависших процессов...\n")
    for proc in psutil.process_iter(['pid', 'name', 'status']):
        try:
            # Если статус процесса указывает на «не отвечает»
            if proc.info['status'] == psutil.STATUS_NOT_RESPONDING:
                log_signal.emit(f"Зависший процесс найден: {proc.info['name']} (PID: {proc.info['pid']}). Завершение...\n")
                proc.kill()
                log_signal.emit(f"Процесс {proc.info['name']} (PID: {proc.info['pid']}) завершён.\n")
        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            log_signal.emit(f"Ошибка обработки процесса: {e}\n")
