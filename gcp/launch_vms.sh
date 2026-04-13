#!/usr/bin/env bash
# Launch GCP VMs for NIH Reproducibility Study reproduction experiments
# Project: us-con-gcp-sbx-0001526-030926
# Region: us-east1
#
# Usage:
#   ./launch_vms.sh           # launch all 5
#   ./launch_vms.sh 01        # launch just Paper 01
#   ./launch_vms.sh 01 02     # launch Papers 01 and 02
#   ./launch_vms.sh status    # check running VMs
#   ./launch_vms.sh teardown  # delete all VMs

set -euo pipefail

PROJECT="us-con-gcp-sbx-0001526-030926"
ZONE="us-east1-b"
NETWORK="projects/${PROJECT}/global/networks/dep-it-fhai01-ce-vpc"
SUBNET="projects/${PROJECT}/regions/us-east1/subnetworks/dep-it-fhai01-ce-vpc-sn-private-01"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── Helper functions ──────────────────────────────────────────────────

create_vm() {
  local name=$1 machine=$2 disk=$3 script=$4 gpu=${5:-""}
  echo "Launching $name ($machine, ${disk}GB SSD${gpu:+, GPU: $gpu})..."

  local gpu_flag=""
  if [ -n "$gpu" ]; then
    gpu_flag="--accelerator=type=$gpu,count=1 --maintenance-policy=TERMINATE"
  fi

  gcloud compute instances create "$name" \
    --project=$PROJECT \
    --zone=$ZONE \
    --machine-type="$machine" \
    --boot-disk-size="${disk}GB" \
    --boot-disk-type=pd-ssd \
    --image-family=ubuntu-2204-lts \
    --image-project=ubuntu-os-cloud \
    --network-interface=network=$NETWORK,subnet=$SUBNET,no-address \
    --labels=project=nih-reproducibility \
    --metadata-from-file=startup-script="$SCRIPT_DIR/$script" \
    --scopes=storage-rw \
    $gpu_flag \
    2>&1 && echo "  ✓ $name created" || echo "  ✗ $name FAILED"
}

check_status() {
  echo "=== NIH Reproducibility VMs ==="
  gcloud compute instances list \
    --project=$PROJECT \
    --filter="labels.project=nih-reproducibility" \
    --format="table(name, zone, machineType.basename(), status, networkInterfaces[0].networkIP)" \
    2>&1
}

teardown() {
  echo "Deleting all NIH Reproducibility VMs..."
  local vms
  vms=$(gcloud compute instances list \
    --project=$PROJECT \
    --filter="labels.project=nih-reproducibility" \
    --format="value(name)" 2>/dev/null)
  if [ -z "$vms" ]; then
    echo "No VMs found."
    return
  fi
  echo "$vms" | while read -r vm; do
    echo "  Deleting $vm..."
    gcloud compute instances delete "$vm" --zone=$ZONE --project=$PROJECT --quiet
  done
  echo "Done."
}

# ── Command dispatch ──────────────────────────────────────────────────

if [ "${1:-}" = "status" ]; then
  check_status
  exit 0
fi

if [ "${1:-}" = "teardown" ]; then
  teardown
  exit 0
fi

echo "=== NIH Reproducibility Study — GCP VM Launch ==="
echo "Project: $PROJECT | Zone: $ZONE"
echo ""

# Define papers and their configs
declare -A PAPERS=(
  ["01"]="repro-paper-01|e2-standard-4|30|paper_01_deseq2.sh|"
  ["02"]="repro-paper-02|e2-standard-8|60|paper_02_cosmoda.sh|"
  ["04"]="repro-paper-04|e2-standard-8|60|paper_04_diffusion_mri.sh|"
  ["08"]="repro-paper-08|n2-standard-32|500|paper_08_tb_pipeline.sh|"
  ["09"]="repro-paper-09|n2-standard-16|200|paper_09_proteomics.sh|"
)

# If specific papers requested, launch only those; otherwise launch all
targets=("$@")
if [ ${#targets[@]} -eq 0 ]; then
  targets=("01" "02" "04" "08" "09")
fi

total_cost=0
for paper in "${targets[@]}"; do
  if [ -z "${PAPERS[$paper]:-}" ]; then
    echo "Unknown paper: $paper (available: ${!PAPERS[*]})"
    continue
  fi
  IFS='|' read -r name machine disk script gpu <<< "${PAPERS[$paper]}"
  create_vm "$name" "$machine" "$disk" "$script" "$gpu"
done

echo ""
echo "=== Estimated costs ==="
echo "  Paper 01 (e2-standard-4):   ~\$0.50  (15-30 min)"
echo "  Paper 02 (e2-standard-8):   ~\$2-3   (1-2 hr)"
echo "  Paper 04 (e2-standard-8):   ~\$2-3   (1-3 hr)"
echo "  Paper 08 (n2-standard-32):    ~\$30-50 (3-6 hr, CPU pipeline)"
echo "  Paper 09 (n2-standard-16):  ~\$10-20 (2-4 hr)"
echo ""
echo "Monitor:"
echo "  ./launch_vms.sh status"
echo "  gcloud compute ssh repro-paper-01 --zone=$ZONE --project=$PROJECT --command='tail -100 /var/log/cloud-init-output.log'"
echo ""
echo "Teardown when done:"
echo "  ./launch_vms.sh teardown"
