import subprocess

def action(log_signal):
    log_signal.emit("Перезапуск аудиосервиса...\n")
    try:
        subprocess.run(["net", "stop", "Audiosrv"], check=True, shell=True)
        subprocess.run(["net", "start", "Audiosrv"], check=True, shell=True)
        log_signal.emit("Аудиосервис перезапущен.\n")
    except Exception as e:
        log_signal.emit(f"Ошибка перезапуска аудиосервиса: {e}\n")
