"""
Just copy and run this; for ROS purposes
bash -c "source /opt/ros/humble/setup.bash && /home/autodrive/Desktop/DCCS/venv/bin/python /home/autodrive/Desktop/DCCS/src/pid.py"
"""

import psutil
from utils import bytes2MB, safe_call, render, HIDE_CURSOR, SHOW_CURSOR, HOME_CLEAR
from csv_logger import log_sensors
from datetime import datetime
import pprint
import time
from dynamic_metrics import compute_dccs, specs, dynamic_scorer_pid, individual_score
from ros_monitor import SensorMonitor
import rclpy
import threading
import argparse
import sys
import os

this_pid = os.getpid()

rclpy.init()

# set once when the script starts, all logs of this session go to logs/<SESSION_STAMP>/
SESSION_STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
from csv_logger import log_sensors

parser = argparse.ArgumentParser(description="Per PID logger.")
parser.add_argument("-r", "--record", action="store_true", help="Record the data to /logs/<timestamp>")
parser.add_argument("-p", "--print_only", action="store_true", help="Only print the data")

args = parser.parse_args()

try:
    import pynvml as nv
    nv.nvmlInit()
except Exception as e:
    print(f"GPU collector: NVML unavailable ({e})")


# Define the names of the processes associated with the sensors
# a specific process name may be tied to multiple PIDs
# We care about the overall utilization for all PIDs under one process name

# TODO: fill these with actual process names

lidar_processes = ['cepton_publisher_node', 'cepton_subscriber_node']
camera_processes = ['camera_driver_node']
gps_processes = ['novatel_oem7_driver_exe']
radar_processes = ['']

CAPTURE_PERIOD_MS = 1000

CAPTURE_PERIOD_NS = CAPTURE_PERIOD_MS *1000000 # don't change

utilities_processes = ['']
utilities_pids = [this_pid, dynamic_scorer_pid]

sim_env_processes = ['CarlaUE4', 'matlab', 'MATLAB', 'UE4Editor']

lidar_util = camera_util = gps_util = None


# TODO: in scripts that process images, colelct the PIDS for each one into a shared file or over ROS then append it


# TODO: A ROS node to log the current perfs of each sensor (point cloud density, camera resolution etc)
# TODO: log the computational footprint of the utilities (MATLAB, this script)


sensor_monitor = SensorMonitor()

def get_pids_gpu(pids):
    last_seen = 0

    o = {'vram': 0, 'sm': 0}

    for i in range(nv.nvmlDeviceGetCount()):
        h = nv.nvmlDeviceGetHandleByIndex(i)

        # compute
        try:
            comp_proc = safe_call(nv.nvmlDeviceGetComputeRunningProcesses, h)
        except nv.NVMLError:
            print("Can't collect GPU compute processes")

        # graphics
        try:
            graphic_proc = safe_call(nv.nvmlDeviceGetGraphicsRunningProcesses, h)
        except nv.NVMLError:
            print("Can't collect GPU graphics processes")

        # utilization %
        try:
            all_processes_pct = safe_call(nv.nvmlDeviceGetProcessUtilization, h, 1793991966951081)
        except nv.NVMLError:
            print("Can't collect GPU compute processes")

        all_processes_vram = comp_proc + graphic_proc

        # print('comp_gpu_pct', comp_gpu_pct)

        if not all_processes_vram:
            print(f"GPU {i:<4} No active processes found.")
            continue

        
        
        for idx, proc in enumerate(all_processes_vram):
            # print(proc)

            
            if proc.pid in pids:
                mem_mib = bytes2MB(proc.usedGpuMemory) if proc.usedGpuMemory else 0
                o['vram'] += mem_mib

        # gpu_ts = 0
        # for idx, proc in enumerate(all_processes_pct):

        #     # take the first timestamp, use that for all
        #     if idx == 0: 
        #         gpu_ts = proc.timeStamp

        #     print('proc', proc)
        #     print('pid', proc.pid)
        #     print('smUtil', proc.smUtil, '%')
        #     print('memUtil', proc.memUtil, '%')

        # last_seen = max(s.timeStamp for s in all_processes_pct)
        # print(last_seen)

        return o

def get_pids_by_process(process_name, allow_partial_match=False):
    pids = []

    try: 
        for process in psutil.process_iter(['pid', 'name']):

                # if (allow_partial_match and process_name in process.info['name']):
                #     # print(process.info)
        
                if process_name == process.info['name'] or (allow_partial_match and process_name in process.info['name']):
                    pids.append(process.info['pid'])
    except psutil.NoSuchProcess():
        print(f"Process {process_name} does not exist.")
    except psutil.AccessDenied():
        print(f"Cannot fetch processes, access denied")
         

    return pids

init_dt = time.monotonic_ns()
last_dt = 0
dt = 0


def main():
    spin_thread = threading.Thread(target=rclpy.spin, args=(sensor_monitor,), daemon=True)
    spin_thread.start()
    print("spin thread started")

    period_s = CAPTURE_PERIOD_MS / 1000
    next_t = time.monotonic()

    sys.stdout.write(HIDE_CURSOR)
    try:
        while True:
            next_t += period_s
            try:
                last_dt = time.monotonic_ns()
                
                # print("Name:", p.name())
                # print("Status:", p.status())
                # print("CPU %:", p.cpu_percent(interval=0.1))
                # print("Memory Info:", p.memory_info())
                # print("Command line:", p.cmdline())

                # print("Reverting VS Code PIDs")

                lidar_pids = []
                camera_pids = []
                gps_pids = []
                radar_pids = []
                sim_env_pids = []


                for lidar_process in lidar_processes:
                    lidar_pids += get_pids_by_process(lidar_process)

                for camera_process in camera_processes:
                    camera_pids += get_pids_by_process(camera_process)

                for gps_process in gps_processes:
                    gps_pids += get_pids_by_process(gps_process)

                for radar_process in radar_processes:
                    radar_pids += get_pids_by_process(radar_process)

                for sim_env_process in sim_env_processes:
                    sim_env_pids += get_pids_by_process(sim_env_process, allow_partial_match=True)

                lidar_util = {'pids': lidar_pids, 'ram': 0, 'cpu': 0, 'gpu': 0, 'score': 0, 'cpu_overall': 0}
                camera_util = {'pids': camera_pids, 'ram': 0, 'cpu': 0, 'gpu': 0, 'score': 0, 'cpu_overall': 0}
                gps_util = {'pids': gps_pids, 'ram': 0, 'cpu': 0, 'gpu': 0, 'score': 0, 'cpu_overall': 0}
                radar_util = {'pids': radar_pids, 'ram': 0, 'cpu': 0, 'gpu': 0, 'score': 0, 'cpu_overall': 0}

                utilities_util = {'pids': utilities_pids, 'ram': 0, 'cpu': 0, 'gpu': 0, 'score': 0, 'cpu_overall': 0}

                sim_env_util = {'pids': sim_env_pids, 'ram': 0, 'cpu': 0, 'gpu': 0, 'score': 0, 'cpu_overall': 0}
                

                for pid in lidar_pids:
                    p = psutil.Process(pid)
                    
                    p_rss = p.memory_info().rss
                    p_cpu = p.cpu_percent(interval=0.2)
                    lidar_util['ram'] += bytes2MB(p_rss)
                    lidar_util['cpu'] += p_cpu
                    


                lidar_util['gpu'] = get_pids_gpu(lidar_pids)
                lidar_util["cpu_overall"] = round(lidar_util['cpu'] / specs['cpu']['threads_total'], 2)
                lidar_util['score'] = individual_score(lidar_util) * 100

                for pid in camera_pids:
                    p = psutil.Process(pid)
                    
                    p_rss = p.memory_info().rss
                    p_cpu = p.cpu_percent(interval=0.2)
                    camera_util['ram'] += bytes2MB(p_rss)
                    camera_util['cpu'] += p_cpu

                camera_util['gpu'] = get_pids_gpu(camera_pids)
                camera_util["cpu_overall"] = round(camera_util['cpu'] / specs['cpu']['threads_total'], 2)
                camera_util['score'] = individual_score(camera_util) * 100

                for pid in gps_pids:
                    p = psutil.Process(pid)
                    
                    p_rss = p.memory_info().rss
                    p_cpu = p.cpu_percent(interval=0.2)
                    gps_util['ram'] += bytes2MB(p_rss)
                    gps_util['cpu'] += p_cpu

                gps_util['gpu'] = get_pids_gpu(gps_pids)
                gps_util["cpu_overall"] = round(gps_util['cpu'] / specs['cpu']['threads_total'], 2)
                gps_util['score'] = individual_score(gps_util) * 100

                for pid in radar_pids:
                    p = psutil.Process(pid)
                    
                    p_rss = p.memory_info().rss
                    p_cpu = p.cpu_percent(interval=0.2)
                    radar_util['ram'] += bytes2MB(p_rss)
                    radar_util['cpu'] += p_cpu

                radar_util['gpu'] = get_pids_gpu(radar_pids)
                radar_util["cpu_overall"] = round(radar_util['cpu'] / specs['cpu']['threads_total'], 2)
                radar_util['score'] = individual_score(radar_util) * 100

                for pid in utilities_pids:
                    p = psutil.Process(pid)
                    
                    p_rss = p.memory_info().rss
                    p_cpu = p.cpu_percent(interval=0.2)
                    utilities_util['ram'] += bytes2MB(p_rss)
                    utilities_util['cpu'] += p_cpu

                utilities_util['gpu'] = get_pids_gpu(utilities_pids)
                utilities_util["cpu_overall"] = round(utilities_util['cpu'] / specs['cpu']['threads_total'], 2)
                utilities_util['score'] = individual_score(utilities_util) * 100

                for pid in sim_env_pids:
                    p = psutil.Process(pid)
                    
                    p_rss = p.memory_info().rss
                    p_cpu = p.cpu_percent(interval=0.2)
                    sim_env_util['ram'] += bytes2MB(p_rss)
                    sim_env_util['cpu'] += p_cpu

                sim_env_util['gpu'] = get_pids_gpu(sim_env_pids)
                sim_env_util["cpu_overall"] = round(sim_env_util['cpu'] / specs['cpu']['threads_total'], 2)
                sim_env_util['score'] = individual_score(sim_env_util) * 100
                

                metrics, dccs = compute_dccs()
                dccs_r = round(dccs * 100, 2)

                ros_snapshot = sensor_monitor.snapshot_sensors()
                
                render(
                    {"LiDAR": lidar_util, "Cam": camera_util,
                    "GPS": gps_util, "Radar": radar_util,
                    "Scripts": utilities_util,
                    "Sim Env": sim_env_util},
                    ros_snapshot,
                    spin_thread.is_alive(),
                    dccs=dccs_r,
                    log_name=SESSION_STAMP
                )
                if not args.print_only:
                    log_sensors(SESSION_STAMP, metrics=metrics, dccs=dccs_r, lidar=lidar_util, camera=camera_util, gps=gps_util, radar=radar_util,
                                ros_camera=ros_snapshot["cam"], ros_lidar=ros_snapshot["lidar"])
                
                pass
            except psutil.Error as e:
                print("Error", e)
            finally:
                sys.stdout.write(SHOW_CURSOR + "\n")
                sys.stdout.flush()

            time.sleep(max(0.0, next_t - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        sensor_monitor.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    main()