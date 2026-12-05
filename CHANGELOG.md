## CHANGELOG
Changes to the way calculations are made.


### 12/03/26: Change in DCCS variables


The overall DCCS used to include:
- A normalized CPU frequency
- The CPU utilization % on a 0 to 1 scale
- Normalized GPU frequency
- Normalized GPU memory
- Normalized GPU %
- Normalized GPU SM clock frequency
- Normalized VRAM

```python
util_score =  (cpu_freq_mhz_norm + cpu_utilization_pct_norm + gpu_mem_clock_mhz_norm + 
                    gpu_mem_pct_norm + gpu_pct_norm + gpu_sm_clock_mhz_norm + gpu_vram_mib_norm) / 7
```

These did not include RAM, and include frequencies which may not reflect on actual utilization

The 4 main variables taken into consideration will be:
- CPU utilization (Overall, not per core)
- GPU Utilization
- GPU VRAM
- RAM Utilization

```python
    util_score =  (cpu_utilization_pct_norm +  
                     + gpu_pct_norm + gpu_vram_mib_norm + ram_util_mb_norm) / 4
```

This makes it clearer when computing the score per process/PID, as MHz per PID is not practical.

The variables used will also be changed in the CSV logger