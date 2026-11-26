import os
import subprocess
import shutil
import re


def _run(cmd: list[str]) -> str:
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        return result.stdout.decode("utf-8", errors="replace").strip()
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""


def _cpu_core_count() -> tuple[int, int]:
    physical: set[str] = set()
    logical = 0
    current_physical = ""

    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("processor"):
                    logical += 1
                elif line.startswith("core id"):
                    current_physical = line.partition(":")[2].strip()
                elif line.startswith("physical id"):
                    socket = line.partition(":")[2].strip()
                    if current_physical:
                        physical.add(f"{socket}_{current_physical}")
    except OSError:
        pass

    cores = len(physical) if physical else logical
    return cores, logical


def _cpu_max_freq_mhz() -> float:
    base = "/sys/devices/system/cpu/cpu0/cpufreq"
    for fname in ("cpuinfo_max_freq", "scaling_max_freq"):
        path = os.path.join(base, fname)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return float(fh.read().strip()) / 1000
        except (OSError, ValueError):
            pass
    return 0.0


def get_cpu() -> str:
    model = "N/A"
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("model name"):
                    _, _, value = line.partition(":")
                    model = value.strip()
                    for noise in ["(R)", "(TM)", "  ", " CPU", " Processor"]:
                        model = model.replace(noise, "")
                    model = " ".join(model.split())
                    break
    except OSError:
        pass

    cores, threads = _cpu_core_count()
    freq_mhz = _cpu_max_freq_mhz()

    suffix = ""
    if cores and threads:
        suffix += f" ({cores}c/{threads}t)"
    if freq_mhz:
        ghz = freq_mhz / 1000
        suffix += f" @ {ghz:.2f} GHz"

    return f"{model}{suffix}" if model != "N/A" else "N/A"


def _gpu_from_lspci() -> list[str]:
    if not shutil.which("lspci"):
        return []

    output = _run(["lspci"])
    gpus: list[str] = []
    pattern = re.compile(
        r"(?:VGA compatible controller|3D controller|Display controller):\s*(.+)",
        re.IGNORECASE,
    )
    for line in output.splitlines():
        m = pattern.search(line)
        if m:
            name = m.group(1).strip()
            for noise in [r"\[.*?\]", r"Rev \w+$", r"\(rev \w+\)$"]:
                name = re.sub(noise, "", name, flags=re.IGNORECASE).strip()
            gpus.append(name)
    return gpus


def _gpu_from_sysfs() -> list[str]:
    gpus: list[str] = []
    drm_base = "/sys/class/drm"
    vendor_map = {
        "0x10de": "NVIDIA GPU",
        "0x1002": "AMD GPU",
        "0x8086": "Intel GPU",
        "0x1414": "Microsoft Virtual GPU",
    }
    try:
        for entry in sorted(os.listdir(drm_base)):
            if re.fullmatch(r"card\d+", entry):
                vendor_path = os.path.join(drm_base, entry, "device", "vendor")
                try:
                    with open(vendor_path, "r", encoding="utf-8") as fh:
                        vendor_id = fh.read().strip()
                    gpus.append(vendor_map.get(vendor_id, f"GPU (vendor {vendor_id})"))
                except OSError:
                    pass
    except OSError:
        pass
    return gpus


def get_gpu() -> str:
    gpus = _gpu_from_lspci()
    if not gpus:
        gpus = _gpu_from_sysfs()
    if not gpus:
        return "N/A"
    return " / ".join(gpus)


def _parse_meminfo() -> dict[str, int]:
    data: dict[str, int] = {}
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    try:
                        data[parts[0].rstrip(":")] = int(parts[1])
                    except ValueError:
                        pass
    except OSError:
        pass
    return data


def _kb_to_human(kb: int) -> str:
    mib = kb / 1024
    if mib >= 1024:
        return f"{mib / 1024:.1f} GiB"
    return f"{mib:.0f} MiB"


def get_memory() -> str:
    mem = _parse_meminfo()
    if not mem:
        return "N/A"

    total_kb = mem.get("MemTotal", 0)
    avail_kb = mem.get("MemAvailable", mem.get("MemFree", 0))
    used_kb = total_kb - avail_kb
    pct = (used_kb / total_kb * 100) if total_kb else 0

    return f"{_kb_to_human(used_kb)} / {_kb_to_human(total_kb)} ({pct:.0f}%)"


def get_disk(mount: str = "/") -> str:
    try:
        stat = os.statvfs(mount)
    except OSError:
        return "N/A"

    block = stat.f_frsize or stat.f_bsize
    total_b = stat.f_blocks * block
    free_b = stat.f_bfree * block
    used_b = total_b - free_b

    def to_human(b: float) -> str:
        for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
            if b < 1024 or unit == "TiB":
                return f"{b:.1f} {unit}"
            b /= 1024
        return f"{b} B"

    pct = (used_b / total_b * 100) if total_b else 0
    return f"{to_human(used_b)} / {to_human(total_b)} ({pct:.0f}%)"


def _resolution_from_xrandr() -> str:
    if not shutil.which("xrandr"):
        return ""
    for line in _run(["xrandr"]).splitlines():
        if "*" in line:
            parts = line.split()
            if parts:
                return parts[0]
    return ""


def _resolution_from_wayland() -> str:
    if shutil.which("wlr-randr"):
        for line in _run(["wlr-randr"]).splitlines():
            if "current" in line.lower():
                parts = line.split()
                if parts:
                    return parts[0].replace("px,", "").strip()

    if shutil.which("swaymsg"):
        import json
        try:
            outputs = json.loads(_run(["swaymsg", "-t", "get_outputs"]))
            for out in outputs:
                if out.get("active"):
                    mode = out.get("current_mode", {})
                    w, h = mode.get("width"), mode.get("height")
                    if w and h:
                        return f"{w}x{h}"
        except (json.JSONDecodeError, KeyError, TypeError):
            pass
    return ""


def _resolution_from_proc() -> str:
    try:
        for entry in sorted(os.listdir("/sys/class/drm")):
            path = f"/sys/class/drm/{entry}/modes"
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as fh:
                    first = fh.readline().strip()
                    if first:
                        return first
    except OSError:
        pass
    return ""


def get_resolution() -> str:
    for fn in (_resolution_from_xrandr, _resolution_from_wayland, _resolution_from_proc):
        res = fn()
        if res:
            return res
    return "N/A"