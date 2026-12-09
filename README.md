Install turbostat (for Ubuntu 22)

sudo apt update
sudo apt install linux-cpupower


## Setup

Make the energy file readable to avoid using sudo every time you need to launch
```bash
sudo chmod o+r /sys/class/powercap/intel-rapl:0/energy_uj
```

## DCCS Framework

## Usage

Make sure to activate a virtual emvironment and install all dependencies.

### For Ubuntu 22.04
Run `pid.py` to start recording the processes per PID; this is for the real sensors
```bash
bash -c "source /opt/ros/humble/setup.bash && python ./src/pid.py"
```

### For Ubuntu 24.04
Run `pid.py` to start recording the processes per PID; this is for the real sensors
```bash
bash -c "source /opt/ros/jazzy/setup.bash && python ./src/pid.py"
```
