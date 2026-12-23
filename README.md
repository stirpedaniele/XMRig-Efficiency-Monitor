# XMRig Efficiency Monitor

A lightweight Python monitoring tool designed to display real-time CPU metrics alongside XMRig mining performance.

The application monitors CPU temperature, usage, frequency and power consumption, retrieves the hashrate from the XMRig HTTP API, and calculates mining efficiency.

## Features

- **CPU Temperature:** Reads CPU temperature from the Linux hardware monitoring interface.
- **CPU Usage:** Calculates CPU utilization using `/proc/stat`.
- **CPU Frequency:** Reads CPU frequencies from `/proc/cpuinfo` and calculates the average.
- **CPU Power Consumption:** Supports two different power monitoring methods.
- **XMRig Hashrate:** Retrieves the current hashrate through the XMRig HTTP API.
- **Efficiency:** Calculates mining efficiency in H/s/W.
- **Configurable Update Interval:** Allows users to choose how frequently metrics are refreshed.

## Requirements

- Linux operating system.
- Python 3 installed.
- Curl installed.
- XMRig running with its HTTP API enabled.

Create or edit the `config.json` file in the same directory as the executable or Python script.

## Configuration

The application uses `config.json` to identify the hardware monitoring interfaces available on the system.

### Example config.json

```json
{
    "interval": 1,
    "xmrig": {
        "url": "http://127.0.0.1:18088/2/summary"
    },
    "cpu": {
        "temperature_path": "/sys/class/hwmon/hwmon1/temp1_input",
        "power_mode": "energy_uj",
        "energy_path": "/sys/class/powercap/intel-rapl:0/energy_uj",
        "energy_max_path": "/sys/class/powercap/intel-rapl:0/max_energy_range_uj",
        "power_path": null
    }
}
```

### 1. Update Interval

```json
"interval": 1
```

Defines the monitoring refresh interval in seconds.

### 2. XMRig API Configuration

```json
"xmrig": {
    "url": "http://127.0.0.1:18088/2/summary"
}
```

Defines the URL used to retrieve mining statistics from XMRig.

Make sure that the HTTP API is enabled in your XMRig configuration and that the configured address and port match your installation.

### 3. CPU Temperature Path

```json
"temperature_path": "/sys/class/hwmon/hwmon1/temp1_input"
```

Specifies the Linux system file containing the CPU temperature.

**How to find your CPU temperature sensor:**

List available hardware monitoring devices:

```bash
ls -l /sys/class/hwmon/
```

Inspect available temperature sensors:

```bash
for f in /sys/class/hwmon/hwmon*/temp*_input; do
    echo "$f: $(cat "$f")"
done
```

Identify the sensor corresponding to your CPU package or CPU core.

You can also inspect the associated labels:

```bash
for f in /sys/class/hwmon/hwmon*/name; do
    echo "$f: $(cat "$f")"
done
```

Use the correct `temp*_input` path in your configuration.

### 4. CPU Power Monitoring

The application supports two different power monitoring modes.

#### Option A: Intel RAPL Energy Monitoring

```json
"power_mode": "energy_uj",
"energy_path": "/sys/class/powercap/intel-rapl:0/energy_uj",
"energy_max_path": "/sys/class/powercap/intel-rapl:0/max_energy_range_uj",
"power_path": null
```

This mode calculates CPU power consumption by measuring the energy consumed over time.

It uses Intel RAPL (Running Average Power Limit), when supported by the CPU and exposed by the Linux kernel.

The required files are:

- `energy_uj`: Current accumulated energy consumption, expressed in microjoules.
- `max_energy_range_uj`: Maximum energy counter value, used to handle counter rollover.

To discover available RAPL interfaces:

```bash
find /sys/class/powercap/ -name energy_uj
```

For the corresponding maximum energy range:

```bash
find /sys/class/powercap/ -name max_energy_range_uj
```

Use the paths belonging to the CPU package you want to monitor.

#### Option B: Direct Power Monitoring

```json
"power_mode": "power_uw",
"energy_path": null,
"energy_max_path": null,
"power_path": "/sys/class/hwmon/hwmon1/power1_input"
```

This mode reads instantaneous power consumption directly from a hardware monitoring interface.

The value must be expressed in microwatts (µW). The application automatically converts it to watts (W).

To search for available power monitoring files:

```bash
find /sys/class/hwmon/ -name power*_input
```

Choose the appropriate sensor corresponding to your CPU.

| Power mode | Required configuration |
|---|---|
| `energy_uj` | `energy_path` and `energy_max_path` |
| `power_uw` | `power_path` |

## Running the Application

Start the monitor using Python:

```bash
sudo python3 xmrig-monitor.py
```

If you are using a compiled executable, run it directly:

```bash
sudo ./xmrig-monitor
```

Make sure `config.json` is located in the same directory as the executable or Python script.

Press `CTRL+C` to exit.

## Output Example

```text
=============================================
        XMRIG EFFICIENCY MONITOR
=============================================

CPU Temperature  : 65.0 °C
CPU Usage        : 50.3 %
CPU Frequency    : 3481 MHz
CPU Power        : 24.97 W
XMRig Hashrate   : 2961.01 H/s
Efficiency       : 118.59 H/s/W

Update Interval  : 1 second(s)
CTRL+C to exit
```

## Troubleshooting

**CPU Temperature displays N/A**
- Check that the configured paths are correct.

**CPU Power displays N/A**
- Check that the configured paths are correct.

**XMRig Hashrate displays N/A**
- Verify the XMRig is running.
- Verify that its HTTP API is enabled.
- Test the endpoint manually.

```bash
curl http://127.0.0.1:18088/2/summary
```

**Configuration error**
- Validate the JSON syntax.
- Check that all required fields are present.
- Make sure `power_mode` is either `energy_uj` or `power_uw`.

## Notes

- The application is designed for Linux systems.
- Hardware monitoring paths depending on CPU architecture, motherboard, kernel and available drivers.

