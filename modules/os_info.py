import os
import platform
import subprocess
import shutil
from datetime import datetime, timedelta


def _run(cmd: list[str]) -> str:
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=3,
        )
        return result.stdout.decode("utf-8", errors="replace").strip()
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""


def get_greeting() -> tuple[str, str, str]:
    hour = datetime.now().hour
    user = os.environ.get("USER") or os.environ.get("LOGNAME") or "usuário"

    if 5 <= hour < 12:
        period, icon, text = "dia", "\U000f0599", "Bom dia"
    elif 12 <= hour < 18:
        period, icon, text = "tarde", "\U000f0595", "Boa tarde"
    elif 18 <= hour < 23:
        period, icon, text = "noite", "\U000f0594", "Boa noite"
    else:
        period, icon, text = "madrugada", "\U000f0146", "Boa madrugada"

    return icon, f"{text}, {user}!", period


def get_user_host() -> str:
    user = os.environ.get("USER") or os.environ.get("LOGNAME") or "unknown"
    host = platform.node() or "unknown"
    return f"{user}@{host}"


def get_device() -> str:
    dmi_base = "/sys/class/dmi/id"
    fields = ["sys_vendor", "product_name", "product_version"]

    generic = {
        "to be filled by o.e.m.", "system product name",
        "system manufacturer", "default string", "none",
        "not specified", "1.0", "version", "",
    }

    parts: list[str] = []
    for fname in fields:
        path = os.path.join(dmi_base, fname)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                value = fh.read().strip()
            if value.lower() not in generic:
                parts.append(value)
        except OSError:
            pass

    if parts:
        seen: set[str] = set()
        unique: list[str] = []
        for p in parts:
            key = p.lower()
            if key not in seen:
                seen.add(key)
                unique.append(p)
        return " ".join(unique)

    return platform.node() or "N/A"


def get_os() -> str:
    if os.path.isfile("/etc/os-release"):
        data: dict[str, str] = {}
        with open("/etc/os-release", "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if "=" in line:
                    key, _, value = line.partition("=")
                    data[key] = value.strip('"')
        return data.get("PRETTY_NAME") or data.get("NAME") or platform.system()
    return platform.system()


def get_kernel() -> str:
    return _run(["uname", "-r"]) or platform.release()


def get_uptime() -> str:
    try:
        with open("/proc/uptime", "r", encoding="utf-8") as fh:
            seconds_total = float(fh.read().split()[0])
    except (OSError, ValueError, IndexError):
        return "N/A"

    td = timedelta(seconds=int(seconds_total))
    days = td.days
    hours, remainder = divmod(td.seconds, 3600)
    minutes = remainder // 60

    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


def get_shell() -> str:
    shell_path = os.environ.get("SHELL", "")
    if shell_path:
        name = os.path.basename(shell_path)
        version = _run([shell_path, "--version"])
        if version:
            first_line = version.splitlines()[0]
            for token in first_line.split():
                if token[0].isdigit() or (len(token) > 1 and token[1].isdigit()):
                    return f"{name} {token.rstrip(',')}"
        return name

    user = os.environ.get("USER") or os.environ.get("LOGNAME", "")
    if user:
        output = _run(["getent", "passwd", user])
        if output:
            parts = output.split(":")
            if len(parts) >= 7:
                return os.path.basename(parts[6])
    return "unknown"


def get_terminal() -> str:
    for var in ("TERM_PROGRAM", "COLORTERM", "TERMINAL"):
        val = os.environ.get(var, "")
        if val and val.lower() not in ("truecolor", "24bit", "256color"):
            return val

    try:
        ppid = os.getppid()
        comm_path = f"/proc/{ppid}/comm"
        if os.path.isfile(comm_path):
            with open(comm_path, "r", encoding="utf-8") as fh:
                comm = fh.read().strip()
            shells = {"bash", "zsh", "fish", "sh", "dash", "ksh", "tcsh"}
            if comm not in shells:
                return comm

            status_path = f"/proc/{ppid}/status"
            if os.path.isfile(status_path):
                with open(status_path, "r", encoding="utf-8") as fh:
                    for line in fh:
                        if line.startswith("PPid:"):
                            gpid = int(line.split()[1])
                            gcomm_path = f"/proc/{gpid}/comm"
                            if os.path.isfile(gcomm_path):
                                with open(gcomm_path, "r", encoding="utf-8") as gf:
                                    return gf.read().strip()
    except (OSError, ValueError):
        pass

    return os.environ.get("TERM", "N/A")


def get_de_wm() -> str:
    for var in ("XDG_CURRENT_DESKTOP", "DESKTOP_SESSION", "GDMSESSION"):
        val = os.environ.get(var, "")
        if val:
            return val

    if os.environ.get("WAYLAND_DISPLAY"):
        return "Wayland"

    wm_names = [
        "openbox", "i3", "sway", "bspwm", "xmonad", "awesome",
        "fluxbox", "icewm", "herbstluftwm", "qtile", "dwm",
    ]
    running = set(_run(["ps", "-e", "-o", "comm="]).splitlines())
    for wm in wm_names:
        if wm in running:
            return wm

    return "N/A"


def get_theme() -> str:
    if shutil.which("gsettings"):
        theme = _run([
            "gsettings", "get",
            "org.gnome.desktop.interface", "gtk-theme"
        ]).strip("'")
        if theme and theme not in ("", "''"):
            return f"{theme} (GTK)"

    home = os.path.expanduser("~")
    for gtk_conf in (
        f"{home}/.config/gtk-4.0/settings.ini",
        f"{home}/.config/gtk-3.0/settings.ini",
        f"{home}/.gtkrc-2.0",
    ):
        if os.path.isfile(gtk_conf):
            try:
                with open(gtk_conf, "r", encoding="utf-8") as fh:
                    for line in fh:
                        if "gtk-theme-name" in line.lower():
                            _, _, val = line.partition("=")
                            theme = val.strip().strip('"').strip("'")
                            if theme:
                                return f"{theme} (GTK)"
            except OSError:
                pass

    kv_conf = f"{home}/.config/Kvantum/kvantum.kvconfig"
    if os.path.isfile(kv_conf):
        try:
            with open(kv_conf, "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("theme="):
                        theme = line.split("=", 1)[1].strip()
                        if theme:
                            return f"{theme} (Kvantum)"
        except OSError:
            pass

    qt5_conf = f"{home}/.config/qt5ct/qt5ct.conf"
    if os.path.isfile(qt5_conf):
        try:
            with open(qt5_conf, "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("style="):
                        theme = line.split("=", 1)[1].strip()
                        if theme:
                            return f"{theme} (Qt5)"
        except OSError:
            pass

    return "N/A"


def _count_output(cmd: list[str]) -> int:
    output = _run(cmd)
    return len([l for l in output.splitlines() if l.strip()]) if output else 0


def get_packages() -> str:
    results: list[str] = []

    managers = [
        ("dpkg",       ["dpkg", "--get-selections"], "dpkg"),
        ("rpm",        ["rpm", "-qa"],               "rpm"),
        ("pacman",     ["pacman", "-Qq"],             "pacman"),
        ("apk",        ["apk", "info"],               "apk"),
        ("xbps-query", ["xbps-query", "-l"],          "xbps"),
        ("eopkg",      ["eopkg", "li"],               "eopkg"),
        ("nix-env",    ["nix-env", "-qa", "--installed"], "nix"),
    ]

    for exe, cmd, label in managers:
        if shutil.which(exe):
            count = _count_output(cmd)
            if count > 0:
                results.append(f"{count} ({label})")
            break

    if shutil.which("flatpak"):
        count = _count_output(["flatpak", "list"])
        if count > 0:
            results.append(f"{count} (flatpak)")

    if shutil.which("snap"):
        count = max(0, _count_output(["snap", "list"]) - 1)
        if count > 0:
            results.append(f"{count} (snap)")

    return ", ".join(results) if results else "N/A"