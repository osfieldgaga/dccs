#!/bin/bash

## Check's the interface's usage every second
# This gives an overall tx and rx, regardless of the number of devices connected to the specific interface

IFACE="eno1" # interface on the cart's computer
while true; do
  R1=$(cat /sys/class/net/$IFACE/statistics/rx_bytes)
  T1=$(cat /sys/class/net/$IFACE/statistics/tx_bytes)
  sleep 1
  R2=$(cat /sys/class/net/$IFACE/statistics/rx_bytes)
  T2=$(cat /sys/class/net/$IFACE/statistics/tx_bytes)
  echo "RX: $(( ($R2 - $R1) / 1024 )) KB/s | TX: $(( ($T2 - $T1) / 1024 )) KB/s"
done