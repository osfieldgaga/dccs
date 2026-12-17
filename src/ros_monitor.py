import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2, Image, CameraInfo
from flir_camera_msgs.msg import ImageMetaData
import time
import threading

class SensorMonitor(Node):
    def __init__(self):
        super().__init__("dccs_sensor_monitor")
        

        self.lidar_subscriber = self.create_subscription(PointCloud2, 
                                                         topic="/cepton_pcl2",
                                                         qos_profile=qos_profile_sensor_data,
                                                         callback=self.lidar_callback)
        
        self._img_once_sub = self.create_subscription(
            Image, '/flir_camera/image_raw', self.img_once_callback, qos_profile_sensor_data)
        
        self.create_subscription(
            CameraInfo, '/flir_camera/camera_info', self.cam_callback, qos_profile_sensor_data)

        self.create_subscription(
                    ImageMetaData, '/flir_camera/meta', self.cam_meta_callback, qos_profile_sensor_data)

        # GPS data
        # self.create_subscription(
        #             CameraInfo, '/flir_camera/camera_info', self.cam_callback, qos_profile_sensor_data)



        # self._lidar_start_time = time.monotonic_ns()
        self._lidar_last_dt = None
        self._lidar_last_stamp = None
        self._cam_last_dt = None
        self._lock = threading.Lock()

        self._cam_static = None   # encoding, step, is_bigendian (from one image)

        self.image_msg = None
        self._raw_img_sub = None

        # LiDAR values
        self.lidar = {
            "sensor_stamp_ns": None,
            "width": None,
            "height": None,
            "npts": None,
            "pt_step": None,
            "cloud_size_bytes": None,
            "is_dense": None,
            "hz_stamp": None,
            "hz": None,
        }

        # Camera values
        self.cam = {
            "sensor_stamp_ns": None,
            "width": None,
            "height": None,
            "npixels": None,          # width * height
            "encoding": None,         # e.g. "rgb8", "mono8", "bayer_rggb8"
            "step": None,             # bytes per row
            "is_bigendian": None,
            "img_size_bytes": None,   # len(msg.data), should equal step * height
            "hz_stamp": None,
            "hz": None,
        }
        

        self.get_logger().info("DCCS Sensor Monitor up.")


    def create_raw_img_sub(self):
        """
        Special function to create a subscriber to the raw image, mainly for the L0 recorder
        """
        self._raw_img_sub = self.create_subscription(
                    Image, '/flir_camera/image_raw', self.cam_callback_raw_img, qos_profile_sensor_data)
                

    def get_img_msg(self):
        """
        Special function get the raw image, mainly for the L0 recorder
        """
        with self._lock:
            return self.image_msg
        

    def img_once_callback(self, msg: Image):
        if self._cam_static is not None:
            return
        self._cam_static = {
            "encoding": msg.encoding,
            "step": msg.step,
            "is_bigendian": msg.is_bigendian,
            "width": msg.width,
            "height": msg.height,
            "npixels": msg.width * msg.height,
        }
        self.destroy_subscription(self._img_once_sub)
        self._img_once_sub = None

    def lidar_callback(self, msg: PointCloud2):
        now = time.monotonic_ns()
        now_stamp_ns = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec

        if self._lidar_last_dt is not None and self._lidar_last_stamp is not None:
            period_ns = now - self._lidar_last_dt
            stamp_period_ns = now_stamp_ns - self._lidar_last_stamp

            with self._lock:
                self.lidar.update({
                    "sensor_stamp_ns": now_stamp_ns,
                    "width": msg.width,
                    "height": msg.height,
                    "npts": msg.width * msg.height,
                    "pt_step": msg.point_step,
                    "cloud_size_bytes": len(msg.data),
                    "is_dense": msg.is_dense,
                    "hz": round(1e9 / period_ns, 2) if period_ns > 0 else None,
                    "hz_stamp": round(1e9 / stamp_period_ns, 2) if stamp_period_ns > 0 else None,
                })


        self._lidar_last_dt = now
        self._lidar_last_stamp = now_stamp_ns

    def cam_callback_raw_img(self, msg: Image):
        """
        This callback is only meant to be used with the L0 recorder since it takes the full image being recorded
        """
        with self._lock:
            self.image_msg = msg # for the L0 monitor that analyzes the image

    def cam_callback(self, msg: CameraInfo):

        now = time.monotonic_ns()
        now_stamp_ns = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec

        static = self._cam_static
        if static is None:
            self._cam_last_dt = now
            self._cam_last_stamp = now_stamp_ns
            return


        if self._cam_last_dt is not None and self._cam_last_stamp is not None:
            period_ns = now - self._cam_last_dt
            stamp_period_ns = now_stamp_ns - self._cam_last_stamp
            static = self._cam_static or {}
            step = static.get("step")

            with self._lock:
                self.cam.update({
                    "sensor_stamp_ns": now_stamp_ns,
                    "encoding": static.get("encoding"),
                    "width": static.get("width"),
                    "height": static.get("height"),
                    "npixels": static.get("width") * static.get("height"),
                    "step": step,
                    "is_bigendian": static.get("is_bigendian"),
                    "img_size_bytes": step * static.get("height") if step else None,
                    "hz": round(1e9 / period_ns, 2) if period_ns > 0 else None,
                    "hz_stamp": round(1e9 / stamp_period_ns, 2) if stamp_period_ns > 0 else None,
                })

        self._cam_last_dt = now
        self._cam_last_stamp = now_stamp_ns

    def cam_meta_callback(self, msg: CameraInfo):
    
            if self._cam_last_dt is not None and self._cam_last_stamp is not None:
                with self._lock:
                    self.cam.update({
                        "exposure_time": msg.exposure_time,
                        "max_exposure_time": msg.max_exposure_time,
                        "gain": msg.gain,
                    })
    

    def snapshot_sensors(self):
        with self._lock:
            return {
                "lidar": dict(self.lidar),
                "cam": dict(self.cam),
            }

    def reset_cam_static(self):
        with self._lock:
            self._cam_static = None
        if self._img_once_sub is None:
            self._img_once_sub = self.create_subscription(
                Image, '/flir_camera/image_raw', self.img_once_callback, qos_profile_sensor_data)


def main(args=None):
    rclpy.init(args=args)

    sensor_monitor = SensorMonitor()

    rclpy.spin(sensor_monitor)

    rclpy.shutdown()

if __name__ == "__main__":
    main()