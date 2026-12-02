# recipe node-postmortem (host tier, any cluster node, READ-ONLY): how the previous boot ended, and the NVMe health counters.
# Reads the journal and the disks' SMART counters only; writes nothing, restarts nothing. Output stays under the card's 1700 bytes.
set -u
echo "host $(hostname -s) up $(cut -d' ' -f1 /proc/uptime)s"
echo "== boots"; journalctl --list-boots --no-pager 2>/dev/null | tail -2 | cut -c1-100
echo "== prev boot, last lines"; journalctl -b -1 -n 6 --no-pager -o short-iso 2>/dev/null | cut -c1-120
echo "== prev boot, kernel err+"; journalctl -b -1 -k -p err --no-pager -o short-iso 2>/dev/null | tail -4 | cut -c1-120
echo "== nvme"
for d in /sys/class/nvme/nvme[0-9]*; do
  [ -e "$d" ] || continue
  n=${d##*/}
  echo "$n $(tr -s ' ' < "$d/model")"
  { nvme smart-log "/dev/$n" 2>/dev/null || smartctl -A "/dev/$n" 2>/dev/null; } | grep -iE 'media|critical.warning|unsafe|percentage' | tr -s ' ' | cut -c1-60
done
echo RECIPE=node-postmortem DONE
