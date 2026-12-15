# One shot install

## Buffers
Increase the kernel buffers

Run this every time you need to run this
```bash
sudo sysctl -w net.core.rmem_max=2147483647
sudo sysctl -w net.core.rmem_default=2147483647
sudo sysctl -w net.ipv4.ipfrag_time=3
sudo sysctl -w net.ipv4.ipfrag_high_thresh=134217728
```

Or run this once to make it permanent
```bash
sudo tee /etc/sysctl.d/60-ros2-large-msgs.conf <<'EOF'
net.core.rmem_max=2147483647
net.core.rmem_default=2147483647
net.ipv4.ipfrag_time=3
net.ipv4.ipfrag_high_thresh=134217728
EOF
sudo sysctl --system
```

## ROS2

### Cyclone
Set up cyclone DDS and create a config file (say in `~/cyclonedds.xml), there the max bandwidth can be set

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<CycloneDDS xmlns="https://cdds.io" xmlns:xsi="http://w3.org" xsi:schemaLocation="https://cdds.io https://githubusercontent.com">
    <Domain id="any">
        <Internal>
            <SocketReceiveBufferSize min="10MB"/>
        </Internal>
    </Domain>
</CycloneDDS>
```

Run this to apply 
```bash
export CYCLONEDDS_URI=file://$HOME/cyclonedds.xml
```
Add it to `~/.bashrc` to make it permanent.

Individual topics' bandwidth can be checked with 

```bash
ros2 topic bw <topic_name>
```