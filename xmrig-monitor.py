#!/usr/bin/env python3

import json
import signal
import sys
import subprocess
import time
from pathlib import Path


# ==========================================
# CONFIGURATION LOADING
# ==========================================

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

CONFIG_PATH = BASE_DIR / "config.json"


def load_config():

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)

        if not isinstance(config, dict):
            raise ValueError("Configuration must be a JSON object")

        interval = config.get("interval")

        if not isinstance(interval, (int, float)) or isinstance(interval, bool) or interval <= 0:
            raise ValueError("Interval must be a positive number")

        xmrig = config.get("xmrig")

        if not isinstance(xmrig, dict) or not xmrig.get("url"):
            raise ValueError("Missing XMRig API URL")

        cpu = config.get("cpu")

        if not isinstance(cpu, dict):
            raise ValueError("Missing CPU configuration")

        if not cpu.get("temperature_path"):
            raise ValueError("Missing CPU temperature path")

        power_mode = cpu.get("power_mode")

        if power_mode not in ("energy_uj", "power_uw"):
            raise ValueError("Invalid CPU power mode")

        if power_mode == "energy_uj":

            if not cpu.get("energy_path"):
                raise ValueError("Missing CPU energy path")

            if not cpu.get("energy_max_path"):
                raise ValueError("Missing CPU maximum energy path")

        elif power_mode == "power_uw":

            if not cpu.get("power_path"):
                raise ValueError("Missing CPU power path")

        return config

    except Exception as e:
        print(f"Configuration error: {e}")
        sys.exit(1)


# ==========================================
# CONFIGURATION INITIALIZATION
# ==========================================

CONFIG = load_config()

INTERVAL = CONFIG["interval"]

XMRIG_URL = CONFIG["xmrig"]["url"]

CPU_CONFIG = CONFIG["cpu"]

CPU_TEMP_PATH = CPU_CONFIG["temperature_path"]

POWER_MODE = CPU_CONFIG["power_mode"]

CPU_ENERGY_PATH = CPU_CONFIG.get("energy_path")
CPU_MAX_ENERGY_PATH = CPU_CONFIG.get("energy_max_path")

POWER_PATH = CPU_CONFIG.get("power_path")


# ==========================================
# SYSTEM FILE READING
# ==========================================

def read_value(path):

    if not path:
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            return int(f.read().strip())

    except (OSError, ValueError):
        return None


# ==========================================
# CPU USAGE MONITORING
# ==========================================

def cpu_usage():

    try:
        with open("/proc/stat", "r") as f:
            values = f.readline().split()

        if not values or values[0] != "cpu" or len(values) < 5:
            return None

        counters = list(map(int, values[1:]))

        idle = counters[3] + counters[4]
        total = sum(counters)

        previous = getattr(cpu_usage, "previous", None)
        cpu_usage.previous = (idle, total)

        if previous is None:
            return None

        delta_idle = idle - previous[0]
        delta_total = total - previous[1]

        if delta_total <= 0 or delta_idle < 0:
            return None

        return max(0.0, min(100.0,
            100.0 * (1.0 - delta_idle / delta_total)
        ))

    except (OSError, ValueError, IndexError):
        return None


# ==========================================
# CPU FREQUENCY MONITORING
# ==========================================

def cpu_frequency():

    total = 0.0
    count = 0

    try:
        with open("/proc/cpuinfo", "r") as f:

            for line in f:

                if line.startswith("cpu MHz"):
                    try:
                        value = float(line.split(":", 1)[1])

                        if value > 0:
                            total += value
                            count += 1

                    except (ValueError, IndexError):
                        continue

        return total / count if count else None

    except OSError:
        return None


# ==========================================
# CPU POWER MONITORING
# ==========================================

def cpu_power():

    # Read instantaneous CPU power
    if POWER_MODE == "power_uw":

        value = read_value(POWER_PATH)

        if value is None or value < 0:
            return None

        return value / 1_000_000

    # Calculate CPU power from energy consumption
    if POWER_MODE == "energy_uj":

        energy1 = read_value(CPU_ENERGY_PATH)

        if energy1 is None or energy1 < 0:
            return None

        start = time.monotonic()

        time.sleep(INTERVAL)

        energy2 = read_value(CPU_ENERGY_PATH)

        elapsed = time.monotonic() - start

        if energy2 is None or energy2 < 0 or elapsed <= 0:
            return None

        if energy2 < energy1:

            max_energy = read_value(CPU_MAX_ENERGY_PATH)

            if max_energy is None or max_energy <= energy1:
                return None

            delta = (max_energy - energy1) + energy2

        else:
            delta = energy2 - energy1

        if delta < 0:
            return None

        return delta / (elapsed * 1_000_000)

    return None


# ==========================================
# CPU TEMPERATURE MONITORING
# ==========================================

def cpu_temperature():

    value = read_value(CPU_TEMP_PATH)

    return value / 1000 if value is not None else None


# ==========================================
# XMRIG HASHRATE MONITORING
# ==========================================

def xmrig_hashrate():

    try:

        result = subprocess.run(
            ["curl", "-fsS", XMRIG_URL],
            capture_output=True,
            text=True,
            timeout=2
        )

        if result.returncode != 0:
            return None

        data = json.loads(result.stdout)

        total = data["hashrate"]["total"]

        if not isinstance(total, list) or len(total) < 2:
            return None

        hashrate = float(total[1])

        if hashrate < 0:
            return None

        return hashrate

    except (subprocess.SubprocessError, OSError,
            ValueError, TypeError, KeyError, IndexError):
        return None


# ==========================================
# VALUE FORMATTING
# ==========================================

def fmt(value, unit, decimals=2):

    if value is None:
        return "N/A"

    return f"{value:.{decimals}f} {unit}"


# ==========================================
# DISPLAY
# ==========================================

def display(temperature, usage, frequency, power, hashrate, efficiency):

    lines = [
        "=" * 45,
        "        XMRIG EFFICIENCY MONITOR",
        "=" * 45,
        "",
        f"CPU Temperature  : {fmt(temperature, '°C', 1)}",
        f"CPU Usage        : {fmt(usage, '%', 1)}",
        f"CPU Frequency    : {fmt(frequency, 'MHz', 0)}",
        f"CPU Power        : {fmt(power, 'W')}",
        f"XMRig Hashrate   : {fmt(hashrate, 'H/s')}",
        f"Efficiency       : {fmt(efficiency, 'H/s/W')}",
        "",
        f"Update Interval  : {INTERVAL} second(s)",
        "CTRL+C to exit"
    ]

    if sys.stdout.isatty():

        output = "\033[H"

        for line in lines:
            output += line + "\033[K\n"

        output += "\033[J"

        sys.stdout.write(output)
        sys.stdout.flush()

    else:
        print("\n".join(lines), flush=True)


# ==========================================
# MAIN MONITOR LOOP
# ==========================================

def monitor():

    interactive = sys.stdout.isatty()

    def stop_monitor(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGINT, stop_monitor)

    if interactive:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()

    try:
        while True:

            start = time.monotonic()

            temperature = cpu_temperature()
            usage = cpu_usage()
            frequency = cpu_frequency()
            power = cpu_power()
            hashrate = xmrig_hashrate()

            efficiency = None

            if power is not None and power > 0 and hashrate is not None:
                efficiency = hashrate / power

            display(
                temperature,
                usage,
                frequency,
                power,
                hashrate,
                efficiency
            )

            elapsed = time.monotonic() - start
            time.sleep(max(0, INTERVAL - elapsed))

    except SystemExit:
        return


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":
    monitor()

