The buffer size for USB devices is set at 16 (MB) by default, this can be a limitation when using a high definition USB camera, causing dropped frames and other issues.

The current value can be checked with:

```bash
cat /sys/module/usbcore/parameters/usbfs_memory_mb
```

And it can be changed with:
```bash
sudo sh -c 'echo 1000 > /sys/module/usbcore/parameters/usbfs_memory_mb'
```
where you can adjust the value 1000 to anything that makes sense for your application. 1000 should be good enough for anything.

Note: this would reset after rebooting, so you'd have to set it everytime you need to run your applications.

Extra note: this param can be useful to simulate a busy system and assess the perfs of the controllers under heavy loads.

