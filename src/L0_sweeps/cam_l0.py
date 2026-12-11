from ros_monitor import SensorMonitor
from pid import camera_util
from dynamic_metrics import compute_dccs
import pprint
import numpy as np
import cv2
import csv
from pathlib import Path

from src.csv_logger import log_sensors

DCCS_FIELDS = ["dccs", "ram_util_mb", "ram_avail_mb", "ram_swap_mb",
               "cpu_freq_mhz", "cpu_utilization_pct", "cpu_temp_c", "cpu_power_w", "params_used"]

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

class L0Recorder(Node):
    def __init__(self):
            super().__init__("cam_L0_recorder")

            self.sensor_monitor = SensorMonitor()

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

    def _get_metrics(self):

        
        ros_snapshot = self.sensor_monitor.snapshot_sensors()
        metrics, dccs = compute_dccs()
        dccs_r = round(dccs * 100, 2)

        return ros_snapshot, metrics, dccs, dccs_r

    def _get_metrics_mock(self):
    
            
            metrics = {
                    "dccs": 42,
                    "ram_util_mb": 4096.5,
                    "ram_avail_mb": 12288.0,
                    "ram_swap_mb": 512.0,
                    "cpu_freq_mhz": 3200.0,
                    "cpu_utilization_pct": 24.7,
                    "cpu_temp_c": 58.2,
                    "cpu_power_w": 45.6,
                    "params_used": {"batch_size": 32, "threads": 4}
                }
        
            fake_util = {
                "pids": ["1", "2", "3"],
                "ram": 0,
                "cpu": 12,
                "cpu_overall": 13,
                "gpu": {
                    "sm": 45,
                    "vram": 32
                },
                "score": 31
            }
        
            metrics = {
                "lidar": fake_util,
                "camera": fake_util,
                "gps": fake_util
            }

            ros_snapshot = {
                 "camera": {
                      "sensor_stamp_ns": 876
                 },
                 "lidar": {
                      "sensor_stamp_ns": 1234
                 }
            }

            dccs = 47
            dccs_r = round(dccs * 100, 2)
            
            return ros_snapshot, metrics, dccs, dccs_r

    def CamL0(self):

        camera = {
                "relative_luminance": "baba",
                "auto_exposure": "shazam",
                "exposure_time": "1 billion"
            }
        CAM_L0_FIELDS = ["relative_luminance", "auto_exposure", "exposure_time"]

        ros, metrics, dccs, dccs_r = self._get_metrics_mock()

        log_sensors("camera", dccs=dccs, is_l0=True, l0_sensor="camera", L0_FIELDS=CAM_L0_FIELDS+DCCS_FIELDS, l0_data=camera, camera=sensors["camera"], ros_camera=ros["camera"])

    def LidarL0():
         print("TBD")

    def GpsL0():
         print("TBD")


def main(self):
    

    # msg_count = 0
    # max_messages = 30
    # interval_ms = 1000

    # sensor_monitor = SensorMonitor()

    # # determine brightness with OpenCV

    # # Read ROS 
    # ros_snapshot = sensor_monitor.snapshot_sensors()
    # camera_ros = ros_snapshot["cam"]

    # metrics, dccs = compute_dccs()
    # dccs_r = round(dccs * 100, 2)


    # # output to L0_datap
    # pprint(camera_ros)
    # pprint(metrics)
    # pprint(dccs)
    # pprint(camera_util)

    self.CamL0()

if __name__ == "__main__":
     main()

    # CAM_L0_FIELDS = ["relative_luminance", "auto_exposure", "exposure_time"]

    # camera = {
    #     "relative_luminance": "baba",
    #     "auto_exposure": "shazam",
    #     "exposure_time": "1 billion"
    # }

    # fake_dccs = {
    #     "dccs": 42,
    #     "ram_util_mb": 4096.5,
    #     "ram_avail_mb": 12288.0,
    #     "ram_swap_mb": 512.0,
    #     "cpu_freq_mhz": 3200.0,
    #     "cpu_utilization_pct": 24.7,
    #     "cpu_temp_c": 58.2,
    #     "cpu_power_w": 45.6,
    #     "params_used": {"batch_size": 32, "threads": 4}
    # }

    # fake_util = {
    #     "pids": ["1", "2", "3"],
    #     "ram": 0,
    #     "cpu": 12,
    #     "cpu_overall": 13,
    #     "gpu": {
    #         "sm": 45,
    #         "vram": 32
    #     },
    #     "score": 31
    # }

    # sensors = {
    #     "lidar": fake_util,
    #     "camera": fake_util,
    #     "gps": fake_util
    # }

    # camera.update(fake_dccs)

    # log_sensors("camera", dccs=1000, is_l0=True, l0_sensor="cam", L0_FIELDS=CAM_L0_FIELDS+DCCS_FIELDS, l0_data=camera, camera=sensors["camera"])
