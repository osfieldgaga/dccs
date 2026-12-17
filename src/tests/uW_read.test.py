def read_sysfs(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


uj = int(read_sysfs("/sys/class/powercap/intel-rapl:0/energy_uj"))

print(uj)