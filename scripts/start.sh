#!/usr/bin/env bash
# Starts CAVT on any Linux machine: on the GPU when there is an NVIDIA one, else on the CPU.
#   bash scripts/start.sh            start
#   bash scripts/start.sh --build    rebuild first
cd "$(dirname "$0")/.."
. scripts/gpu.sh
if ! docker compose up -d ${1:+--build}; then
    if [ "$COMPOSE_FILE" != "docker-compose.yml" ]; then
        echo "Docker could not use the GPU (NVIDIA Container Toolkit missing?): starting on the CPU instead."
        export COMPOSE_FILE="docker-compose.yml"
        docker compose up -d --build
    fi
fi
echo "UI: http://localhost:8081   (wait about a minute for the AI service to load its models)"
