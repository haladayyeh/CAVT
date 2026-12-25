# Uses the NVIDIA GPU when this machine has one, and changes nothing on a machine without one (Linux / macOS).
# Source it before any docker compose command:   . scripts/gpu.sh
# Same rules as scripts/gpu.ps1:  CAVT_GPU=0 forces the CPU, CAVT_GPU=1 the GPU without asking nvidia-smi.
cavt_has_gpu() {
    [ "${CAVT_GPU:-}" = "0" ] && return 1
    [ "${CAVT_GPU:-}" = "1" ] && return 0
    command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1
}
if cavt_has_gpu; then
    export COMPOSE_FILE="docker-compose.yml:docker-compose.gpu.yml"
    echo "GPU found ($(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | head -1)): the AI service runs on it."
else
    export COMPOSE_FILE="docker-compose.yml"
    echo "No NVIDIA GPU: everything runs on the CPU."
fi
