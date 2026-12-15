Install turbostat

sudo apt update
sudo apt install linux-cpupower


## Setup

Make the energy file readable to avoid using sudo every time you need to launch
```bash
sudo chmod o+r /sys/class/powercap/intel-rapl:0/energy_uj
```

And just in case, run this to set up ROS
```bash
source /opt/ros/humble/setup.bash
```

## DCCS Framework

## Usage
Run `dccs.py` to start recording the processes per PID; this is for the real sensors
```bash
bash -c "source /opt/ros/humble/setup.bash && /home/autodrive/Desktop/DCCS/venv/bin/python /home/autodrive/Desktop/DCCS/src/dccs.py"
```
