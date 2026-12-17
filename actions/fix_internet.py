import subprocess

def action(log_signal):
    log_signal.emit("Выполнение настроек интернет-соединения...\n")
    commands = [
        ["netsh", "int", "ip", "reset"],
        ["netsh", "winsock", "reset"],
        ["ipconfig", "/flushdns"],
        ["ipconfig", "/release"],
        ["ipconfig", "/renew"],
        ["ipconfig", "/registerdns"],
        ["netsh", "winhttp", "reset", "proxy"]
    ]

    for cmd in commands:
        try:
            subprocess.run(cmd, check=True, shell=True)
            log_signal.emit(f"Команда {' '.join(cmd)} выполнена успешно.\n")
        except Exception as e:
            log_signal.emit(f"Ошибка при выполнении команды {' '.join(cmd)}: {e}\n")
