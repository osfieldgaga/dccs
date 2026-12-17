from pathlib import Path
import time
import pprint
import subprocess
import signal
import os
from l0 import L0Recorder
from l0_sweep_tracker import init_tracker, update_point, get_status
from l0 import LOG_PATH


# Sweep params, ideally a condif file, json or something

# Camera
L0_PATH = Path(__file__).resolve().parent.parent / "L0_sweeps"
LAUNCH_FILE = L0_PATH / "driver_node_l0_sweeps.launch.py"
PARAM_FILE  = Path.home() / "Desktop" / "MRC" / "chameleon.yaml"



def set_frame_rate(freq):
    result = subprocess.run(
        ["ros2", "param", "set", "/flir_camera", "frame_rate", str(float(freq))],
        capture_output=True, text=True, timeout=10,
    )
    if "successful" not in result.stdout:
        raise RuntimeError(f"frame_rate set failed: {result.stdout.strip()} {result.stderr.strip()}")

    return result

def get_frame_rate():
    result = subprocess.run(
        ["ros2", "param", "get", "/flir_camera", "frame_rate"],
        capture_output=True, text=True, timeout=10,
    )
    if result.returncode != 0 or "value is:" not in result.stdout:
        raise RuntimeError(f"frame_rate get failed: {result.stdout.strip()} {result.stderr.strip()}")

    return float(result.stdout.rsplit(":", 1)[1].strip())

def stop_driver(proc):
    if proc.poll() is not None:
        return                                  # already dead
    try:
        os.killpg(proc.pid, signal.SIGINT)
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
    except ProcessLookupError:
        pass                                    # group already gone

def cam_sweep():
    recorder = None
    try:
        recorder = L0Recorder()
    except:
        pass
   
    CAMERA="chameleon3"
    ENV = "indoor_bright" #only thing that needs to be changed manually



    # require driver restart
    RESOLUTIONS = ["2048x1536", "1920x1280", "960x640"]
    ENCODINGS= ["BayerRG8", "RGB8"]

    # can be changed on the fly
    FREQUENCIES = [55, 40, 30, 20, 15, 10, 5, 1]

    # RESOLUTIONS = ["960x640"]
    # ENCODINGS= ["BayerRG8", "RGB8"]

    # can be changed on the fly
    # FREQUENCIES = [1, 5]

    log_dir = LOG_PATH / CAMERA
    log_dir.mkdir(parents=True, exist_ok=True)

    TRACKER = log_dir / "sweep_status.json"
    init_tracker(TRACKER, ENV, RESOLUTIONS, ENCODINGS, FREQUENCIES)
  

    try:
        for res in RESOLUTIONS:
            driver = None
            w, h = res.split("x")

            for enc in ENCODINGS:
                print(f"Setting resolution and encoding to {res} and {enc}")

                driver = subprocess.Popen(
                    [
                        "ros2", "launch", str(LAUNCH_FILE),
                        "camera_type:=chameleon",
                        'serial:="19026009"',
                        f"parameter_file:={PARAM_FILE}",
                        f"image_width:={w}",
                        f"image_height:={h}",
                        f'pixel_format:="{enc}"',
                    ],
                    start_new_session=True,   # own process group, so killpg gets the driver too
                )

                time.sleep(5)
                if driver.poll() is not None:
                    print(f"driver died for {res} {enc}, skipping")
                    driver = None
                    continue
                recorder.get_local_ros_monitor().reset_cam_static()

                for freq in FREQUENCIES:
                    if get_status(TRACKER, ENV, res, enc, freq) == "done":
                        continue   

                    # if enc == "RGB8" and freq > 20: # with RGB8, max freq is approx 20.9 Hz
                    #     update_point(TRACKER, ENV, res, enc, freq, "skipped", f"with RGB8, max freq is approx 20.9 Hz")
                    #     continue

                    print(f"Setting fequency to {freq}")

                    print(f"")

                    # change freq
                    try:
                        set_frame_rate(freq)
                    
                        # check if within the expected range
                        time.sleep(2)
                        if get_frame_rate() != freq:
                            print("Freq param not set succesfully after delay")
                            update_point(TRACKER, ENV, res, enc, freq, "failed", f"Requested {freq}, after 2 seconds, was {get_frame_rate()}")
                            continue

                        

                        if recorder is not None:
                                recorder.record(
                                    date = "12162026",
                                    camera = CAMERA,
                                    resolution = res,
                                    frequency = freq,
                                    environment = "indoor_dark",
                                    record_ros_bag=False
                                )

                        # time.sleep(1)

                        update_point(TRACKER, ENV, res, enc, freq, "done")
                    except (RuntimeError, subprocess.TimeoutExpired) as e:
                            print(f"skip {res} {enc} {freq}: {e}")
                            continue
                    except Exception as e:
                        update_point(TRACKER, ENV, res, enc, freq, "failed", str(e))
                        continue

                stop_driver(driver)
                driver = None
    
    finally:
        if driver is not None:
            stop_driver(driver)
        if recorder is not None:
            recorder.shutdown()  

                


if __name__ == "__main__":
    
    cam_sweep()
    

    print("done")

    # except KeyboardInterrupt:
    #     print("Interrupted")
    #     # if driver is not None:
    #     #     os.killpg(driver.pid, signal.SIGINT)
    #     #     driver.wait(timeout=15)
    #     #     driver.send_signal(signal.SIGINT)