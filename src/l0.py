import pprint
import numpy as np
import cv2
from cv_bridge import CvBridge
from dccs import DCCS
import time
import json
import subprocess, signal
from pathlib import Path
import shutil

from csv_logger import log_sensors, PARAMS_USED

DCCS_FIELDS = ["dccs", "ram_util_mb", "ram_avail_mb", "ram_swap_mb",
               "cpu_freq_mhz", "cpu_utilization_pct", "cpu_temp_c", "cpu_power_w", "params_used"]

ENVIRONMENTS = ["daylight", "night", "indoor_bright", "indoor_dark"]

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2, Image, CameraInfo

BASE_FIELDS = ["timestamp", "pids", "ram", "cpu", "cpu_overall", "gpu_vram", "gpu_sm", "score"]

ROS_FIELDS = {
    "lidar": ["sensor_stamp_ns", "width", "height", "npts", "pt_step",
              "cloud_size_bytes", "is_dense", "hz", "hz_stamp"],
    "camera": ["sensor_stamp_ns", "width", "height", "npixels", "encoding", "step",
               "is_bigendian", "img_size_bytes", "hz", "hz_stamp"],
}

L0_PATH = Path(__file__).resolve().parent.parent / "L0_sweeps"
LOG_PATH = L0_PATH / "L0_data"

class L0Recorder(Node):
    def __init__(self):
            super().__init__("cam_L0_recorder")

            # self.sensor_monitor = SensorMonitor()
            self.br = CvBridge()

            self.scorer = None
            try:
                self.scorer = DCCS()
            except Exception as e:
                print("Couldn't create scorer in L0 init:", e)
                if self.scorer is not None:
                    self.scorer.stop_spin()

            # self.local_ros_monitor = None

            if self.scorer is not None:
                #  self.scorer.start_spin()
                 self.local_ros_monitor = self.scorer.get_sensor_monitor()

                 print("local monitor", self.local_ros_monitor.get_img_msg())
            else:
                 print("Couldn't get sensor monitor")

            self.local_ros_monitor.create_raw_img_sub()

            
                 
    @staticmethod
    def _brightness_features(bgr):
        
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0

        # sRGB -> linear
        lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        Y = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]  # 0-1

        # CIE L* (0-100) using float input
        L = cv2.cvtColor(rgb, cv2.COLOR_RGB2Lab)[..., 0]

        return {
            "lum_mean": float(Y.mean()),          # relative luminance, 0-1
            "L_mean": float(L.mean()),            # perceptual lightness, 0-100
            "L_std": float(L.std()),              # global contrast
            "frac_dark": float((L < 10).mean()),  # near-black pixels
            "frac_clip": float((L > 95).mean()),  # blown-out pixels
        }

    def save_l0_static(self, data, save_path):
        
        with open(save_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)

    def get_local_scorer(self):
            return self.scorer
    
    def get_local_ros_monitor(self):
        return self.scorer.get_sensor_monitor()

    def shutdown(self):
        if self.scorer is not None:
            self.scorer.stop_spin()
            self.scorer.sensor_monitor.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

    def _CamL0(self, csv_logs_path_dir, session_id="camera", run_id="", environment="indoor_dark"):

        msg = self.get_local_ros_monitor().get_img_msg()
        cam_brightness_features = None

        if msg is not None:
            # print("msg:", msg)
            cv_image = self.br.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            # print("Brightness features")
            # print(self._brightness_features(cv_image))
            cam_brightness_features = self._brightness_features(cv_image)
        else:
             print("No image")

        
        if cam_brightness_features is not None:
            camera = {
                            "relative_luminance": cam_brightness_features["lum_mean"],
                            "L_mean": cam_brightness_features["L_mean"],               # relative luminance, 0-1
                            "L_std": cam_brightness_features["L_std"],              # global contrast
                            "frac_dark": cam_brightness_features["frac_dark"],  # near-black pixels
                            "frac_clip": cam_brightness_features["frac_clip"],  # blown-out pixels
                            "auto_exposure": "Off",
                            "set_hz": "55",
                            "set_encoding": "bayer_rggb8",
                            "environment": environment,
                            "run_id": run_id
                        }
        CAM_L0_FIELDS = ["run_id", "environment", "auto_exposure", "relative_luminance", "L_mean", "L_std", "frac_dark", "frac_clip", "set_hz", "set_encoding"]

        

        try:
             
            dccs, metrics, utils, ros_snapshot = self.scorer.sample_dccs()


            # party trick: just merge the DCCS metrics into the camera for simplicity
            for resource, metric in metrics.items():
                 camera.update(metric)

            camera.update({"dccs": dccs,
                           "params_used": PARAMS_USED,})
            # end of the party trick
            

    
            log_sensors(session_id,
                        log_dir_path= csv_logs_path_dir,
                        dccs=dccs, 
                        is_l0=True, 
                        l0_sensor="camera", 
                        L0_FIELDS=CAM_L0_FIELDS+DCCS_FIELDS, 
                        l0_data=camera, 
                        camera=utils["camera"], 
                        ros_camera=ros_snapshot["cam"])
        except Exception as e:
            print("Exception in CamL0:", e)
            print("Did you run sudo chmod o+r /sys/class/powercap/intel-rapl:0/energy_uj? No you didn't. Do it.")
            if self.scorer is not None:
                self.scorer.stop_spin()

    def _LidarL0():
         print("TBD")

    def _GpsL0():
         print("TBD")

    def record(self, date, record_ros_bag = False, camera=None, resolution=None, frequency=None, environment=None):
        if not self.scorer.spin_thread.is_alive():
            raise RuntimeError("ROS spin thread is dead, sensor data would be stale")

        print("Log path:",LOG_PATH)

        

        INTERVAL_S  = 1.0   # seconds between records
        MAX_RECORDS = 30     # rows to write, then exit
        WARMUP_S    = 2.0   # let messages arrive before the first record
    
        # DATE = "12152026"
        # CAMERA = "chameleon3"
        # RESOLUTION = "2048x1536"
        # SET_FREQ = 1.0
        # ENV = "indoor_bright"

        DATE = date
        CAMERA = camera
        RESOLUTION = resolution
        SET_FREQ = frequency
        ENV = environment

        log_dir = LOG_PATH / CAMERA / RESOLUTION
        
        bags_dir = log_dir / "bags"
        data_dir = log_dir / "data"

        log_dir.mkdir(parents=True, exist_ok=True)
        bags_dir.mkdir(parents=True, exist_ok=True)
        data_dir.mkdir(parents=True, exist_ok=True)

        # copy the static.json file
        shutil.copy2("./static.json", f"{LOG_PATH}/{CAMERA}/_static.json")
        # new_static = Path(f"{LOG_PATH}/{CAMERA}/static.json")
        # new_static.rename(f"{LOG_PATH}/{CAMERA}/_static.json")
    
        w, h = map(int, RESOLUTION.split("x"))

        if record_ros_bag:
            bag_path = f"{bags_dir}/{DATE}_{CAMERA}_{RESOLUTION}_{SET_FREQ}hz_{ENV}"
            print("Saving ros bag in", bags_dir)

            bag_proc = subprocess.Popen(
            ["ros2", "bag", "record", "-s", "mcap", "-o", bag_path, "/flir_camera/image_raw", "/flir_camera/camera_info", "/flir_camera/meta"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    
        # recorder = None
        try:
            # recorder = L0Recorder()
    
            self.save_l0_static({
                # run identity
                "date": DATE,
                "sensor_type": "camera",
                "camera": CAMERA,
                "environment": ENV,
    
                # sensor parameters being swept
                "resolution": RESOLUTION,
                "width_px": w,
                "height_px": h,
                "pixels_per_frame": w * h,
                "set_freq_hz": float(SET_FREQ),
    
                # buffers (fill in manually)
                "driver_buffer_count": 4,     # camera driver / acquisition buffers
                "ros_pub_queue_size": 4,      # publisher QoS depth
                "ros_sub_queue_size": 5,      # subscriber QoS depth
                "usbfs_memory_mb": 1000,     # net.core.rmem / GigE receive buffer, if relevant
                "ipfrag_time_s": 3,
                "ipfrag_high_thresh_bytes": 134217728,
                "rmw_implementation": "rmw_cyclonedds_cpp",
    
                # recording config
                "interval_s": INTERVAL_S,
                "max_records": MAX_RECORDS,
                "warmup_s": WARMUP_S,
            },
            save_path=f"{LOG_PATH}/{CAMERA}/{RESOLUTION}/L0_static.json"
            )
    
            time.sleep(WARMUP_S)
    
            next_t = time.monotonic()
            for i in range(MAX_RECORDS):
                t0 = time.monotonic()
    
                self._CamL0(
                    session_id=f"camera_{CAMERA}_{RESOLUTION}",
                    run_id=f"{DATE}_{SET_FREQ}Hz_{ENV}",
                    csv_logs_path_dir=data_dir,
                    environment=environment
                )
                # recorder.LidarL0()
                # recorder.GpsL0()
                print(f"--- record {i + 1}/{MAX_RECORDS} done in {time.monotonic() - t0:.2f}s")
    
                next_t += INTERVAL_S
                time.sleep(max(0.0, next_t - time.monotonic()))
    
        except KeyboardInterrupt:
            print("\nInterrupted")
        finally:
            if record_ros_bag:
                bag_proc.send_signal(signal.SIGINT)   # SIGINT, not kill, so the bag gets finalized
                bag_proc.wait(timeout=10)
            # if self is not None and self.scorer is not None:
            #     self.scorer.stop_spin()
            # if rclpy.ok():
            #     rclpy.shutdown()


def main():
    # recorder = None
    # try:
    #     recorder = L0Recorder()
    # except:
    #     pass

    # if recorder is not None:
    #     recorder.record(
    #         date = "__12152026",
    #         camera = "__xx_chameleon3",
    #         resolution = "2048x1536",
    #         frequency = 1.0,
    #         environment = "indoor_bright",
    #         record_ros_bag=False
    #     )

    print("done")
    
if __name__ == "__main__":
     main()
