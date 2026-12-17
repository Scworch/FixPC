import os
import subprocess


def _user_path(*parts):
    profile = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    return os.path.join(profile, *parts) if profile else None


def _new_summary():
    return {
        "bytes": 0,
        "files": 0,
        "folders": 0,
        "skipped": 0,
        "command_failures": 0,
    }


def _report_progress(summary, progress_callback):
    if progress_callback:
        progress_callback(summary.copy())


def _skip(path, error, log_signal, summary, progress_callback):
    summary["skipped"] += 1
    log_signal.emit(f"  Пропуск {path}: {error}\n")
    _report_progress(summary, progress_callback)


def _delete_entry(path, log_signal, summary, progress_callback):
    is_junction = getattr(os.path, "isjunction", lambda value: False)
    if is_junction(path):
        try:
            os.rmdir(path)
        except OSError as error:
            _skip(path, error, log_signal, summary, progress_callback)
            return
        summary["folders"] += 1
    elif os.path.islink(path):
        try:
            os.remove(path)
        except OSError as error:
            _skip(path, error, log_signal, summary, progress_callback)
            return
        summary["files"] += 1
    elif os.path.isdir(path):
        try:
            with os.scandir(path) as entries:
                children = [entry.path for entry in entries]
        except OSError as error:
            _skip(path, error, log_signal, summary, progress_callback)
            return

        for child in children:
            _delete_entry(child, log_signal, summary, progress_callback)

        try:
            os.rmdir(path)
        except OSError as error:
            _skip(path, error, log_signal, summary, progress_callback)
            return
        summary["folders"] += 1
    else:
        try:
            size = os.path.getsize(path)
            os.remove(path)
        except OSError as error:
            _skip(path, error, log_signal, summary, progress_callback)
            return
        summary["files"] += 1
        summary["bytes"] += size

    log_signal.emit(f"  Удалено: {path}\n")
    if (summary["files"] + summary["folders"]) % 20 == 0:
        _report_progress(summary, progress_callback)


def clear_directory_contents(path, log_signal, summary=None, progress_callback=None):
    if summary is None:
        summary = _new_summary()

    is_junction = getattr(os.path, "isjunction", lambda value: False)
    if os.path.islink(path) or is_junction(path):
        _skip(path, "символическая ссылка", log_signal, summary, progress_callback)
        return summary
    if not os.path.isdir(path):
        log_signal.emit(f"Путь не найден или недоступен: {path}\n")
        return summary

    log_signal.emit(f"Очистка содержимого: {path}\n")
    try:
        with os.scandir(path) as entries:
            children = [entry.path for entry in entries]
    except OSError as error:
        _skip(path, error, log_signal, summary, progress_callback)
        return summary

    for child in children:
        _delete_entry(child, log_signal, summary, progress_callback)

    _report_progress(summary, progress_callback)
    return summary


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
        return False
    except OSError as error:
        log_signal.emit(f"Не удалось запустить команду: {error}\n")
        return False
    else:
        output = result.stdout or ""
        if result.stderr:
            output += result.stderr
        if output:
            log_signal.emit(output)
        log_signal.emit("Команда выполнена успешно.\n")
        return True


def action(log_signal, clear_recycle_bin=False, progress_callback=None):
    summary = _new_summary()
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
            clear_directory_contents(path, log_signal, summary, progress_callback)

    for command in (
        ["DISM", "/Online", "/Cleanup-Image", "/AnalyzeComponentStore"],
        ["DISM", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
    ):
        if not _run_command(command, log_signal):
            summary["command_failures"] += 1

    if clear_recycle_bin:
        log_signal.emit("Очищаем корзину...\n")
        if not _run_command(
            ["PowerShell", "-Command", "Clear-RecycleBin -Force"], log_signal
        ):
            summary["command_failures"] += 1

    _report_progress(summary, progress_callback)
    return summary
