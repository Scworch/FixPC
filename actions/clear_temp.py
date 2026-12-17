import os
import shutil
import subprocess


def _user_path(*parts):
    profile = os.environ.get("USERPROFILE")
    return os.path.join(profile, *parts) if profile else None


def clear_directory_contents(path, log_signal):
    is_junction = getattr(os.path, "isjunction", lambda value: False)
    if os.path.islink(path) or is_junction(path):
        log_signal.emit(f"Пропуск символической ссылки: {path}\n")
        return
    if not os.path.isdir(path):
        log_signal.emit(f"Путь не найден или недоступен: {path}\n")
        return

    log_signal.emit(f"Очистка содержимого: {path}\n")
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        shutil.rmtree(entry.path)
                        log_signal.emit(f"  Удалена папка: {entry.path}\n")
                    else:
                        os.remove(entry.path)
                        log_signal.emit(f"  Удалён файл: {entry.path}\n")
                except OSError as error:
                    log_signal.emit(f"  Пропуск {entry.path}: {error}\n")
    except OSError as error:
        log_signal.emit(f"  Пропуск папки {path}: {error}\n")


def _run_command(command, log_signal):
    log_signal.emit(f"Выполнение: {' '.join(command)}\n")
    try:
        result = subprocess.run(
            command, check=True, capture_output=True, text=True,
            encoding="mbcs", errors="replace"
        )
    except subprocess.CalledProcessError as error:
        output = error.stdout or ""
        if error.stderr:
            output += error.stderr
        if output:
            log_signal.emit(output)
        log_signal.emit(f"Команда завершилась с ошибкой (код {error.returncode}).\n")
    except OSError as error:
        log_signal.emit(f"Не удалось запустить команду: {error}\n")
    else:
        output = result.stdout or ""
        if result.stderr:
            output += result.stderr
        if output:
            log_signal.emit(output)
        log_signal.emit("Команда выполнена успешно.\n")


def action(log_signal, clear_recycle_bin=False):
    paths = [
        os.environ.get("TEMP"),
        r"C:\Windows\Temp",
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "SoftwareDistribution", "Download"),
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Prefetch"),
        os.path.join(os.environ["LocalAppData"], "Microsoft", "Windows", "INetCache")
        if os.environ.get("LocalAppData") else None,
        os.path.join(os.environ["LocalAppData"], "Microsoft", "Windows", "WebCache")
        if os.environ.get("LocalAppData") else None,
        _user_path("AppData", "Local", "Temp"),
        os.path.join(os.environ["AppData"], "Microsoft", "Windows", "Recent")
        if os.environ.get("AppData") else None,
        os.path.join(os.environ["LocalAppData"], "CrashDumps")
        if os.environ.get("LocalAppData") else None,
        os.path.join(os.environ["ProgramData"], "Microsoft", "Windows", "WER", "ReportQueue")
        if os.environ.get("ProgramData") else None,
        os.path.join(os.environ["ProgramData"], "Microsoft", "Windows", "WER", "ReportArchive")
        if os.environ.get("ProgramData") else None,
        r"C:\Windows\SoftwareDistribution\DataStore",
        os.path.join(os.environ.get("SystemDrive", "C:"), "$WINDOWS.~BT"),
        _user_path("AppData", "Local", "NVIDIA", "GLCache"),
        _user_path("AppData", "Local", "NVIDIA", "DXCache"),
        _user_path("AppData", "Local", "D3DSCache"),
        r"C:\ProgramData\Package Cache",
        _user_path(".cache"),
    ]

    for path in paths:
        if path:
            clear_directory_contents(path, log_signal)

    for command in (
        ["DISM", "/Online", "/Cleanup-Image", "/AnalyzeComponentStore"],
        ["DISM", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
    ):
        _run_command(command, log_signal)

    if clear_recycle_bin:
        log_signal.emit("Очищаем корзину...\n")
        _run_command(["PowerShell", "-Command", "Clear-RecycleBin -Force"], log_signal)
