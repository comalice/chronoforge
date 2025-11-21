#!/usr/bin/env bash
# ============================================================================
# ChronoForge Health Check Script
# ============================================================================
# Checks the health of all ChronoForge services
# Usage: ./scripts/health-check.sh [--wait]
# ============================================================================

# Colors
CYAN='\033[36m'
GREEN='\033[32m'
YELLOW='\033[33m'
RED='\033[31m'
BOLD='\033[1m'
DIM='\033[2m'
RESET='\033[0m'

# Configuration
MAX_WAIT=120  # Maximum seconds to wait in --wait mode
WAIT_MODE=false

if [ "$1" = "--wait" ]; then
    WAIT_MODE=true
fi

# Service definitions: name, url, type (http/tcp)
declare -A SERVICES=(
    ["PostgreSQL"]="localhost:5432:tcp"
    ["MinIO"]="http://localhost:9000/minio/health/live:http"
    ["Qdrant"]="http://localhost:6333/healthz:http"
    ["Temporal"]="localhost:7233:tcp"
    ["Temporal UI"]="http://localhost:8080:http"
    ["LakeFS"]="http://localhost:8000/api/v1/healthcheck:http"
    ["TEI (Embeddings)"]="http://localhost:8081/health:http"
    ["API"]="http://localhost:8001/health:http"
    ["Web"]="http://localhost:3000:http"
)

# Order for display
SERVICE_ORDER=(
    "PostgreSQL"
    "MinIO"
    "Qdrant"
    "Temporal"
    "Temporal UI"
    "LakeFS"
    "TEI (Embeddings)"
    "API"
    "Web"
)

check_tcp() {
    local host_port=$1
    local host=${host_port%:*}
    local port=${host_port#*:}

    if command -v nc &> /dev/null; then
        nc -z "$host" "$port" 2>/dev/null
    elif command -v bash &> /dev/null; then
        timeout 2 bash -c "cat < /dev/null > /dev/tcp/$host/$port" 2>/dev/null
    else
        return 1
    fi
}

check_http() {
    local url=$1
    local response
    response=$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 2 --max-time 5 "$url" 2>/dev/null)
    [ "$response" = "200" ] || [ "$response" = "204" ]
}

check_service() {
    local name=$1
    local config=${SERVICES[$name]}
    local endpoint=${config%:*}
    local type=${config##*:}

    if [ "$type" = "tcp" ]; then
        check_tcp "$endpoint"
    else
        check_http "$endpoint"
    fi
}

print_status() {
    local name=$1
    local status=$2
    local config=${SERVICES[$name]}
    local endpoint=${config%:*}

    printf "  %-18s " "$name"

    if [ "$status" = "ok" ]; then
        echo -e "${GREEN}● healthy${RESET}  ${DIM}$endpoint${RESET}"
    elif [ "$status" = "starting" ]; then
        echo -e "${YELLOW}○ starting${RESET} ${DIM}$endpoint${RESET}"
    else
        echo -e "${RED}○ down${RESET}     ${DIM}$endpoint${RESET}"
    fi
}

run_health_check() {
    local all_healthy=true

    echo -e "${BOLD}Service Health Status${RESET}"
    echo -e "${DIM}─────────────────────────────────────────────────────────────${RESET}"

    for service in "${SERVICE_ORDER[@]}"; do
        if check_service "$service"; then
            print_status "$service" "ok"
        else
            print_status "$service" "down"
            all_healthy=false
        fi
    done

    echo -e "${DIM}─────────────────────────────────────────────────────────────${RESET}"

    if $all_healthy; then
        return 0
    else
        return 1
    fi
}

# Main execution
if $WAIT_MODE; then
    echo -e "${CYAN}Waiting for services to become healthy...${RESET}"
    echo ""

    start_time=$(date +%s)

    while true; do
        if run_health_check 2>/dev/null; then
            echo ""
            echo -e "${GREEN}${BOLD}All services are healthy!${RESET}"
            exit 0
        fi

        current_time=$(date +%s)
        elapsed=$((current_time - start_time))

        if [ $elapsed -ge $MAX_WAIT ]; then
            echo ""
            echo -e "${RED}${BOLD}Timeout: Some services failed to start within ${MAX_WAIT}s${RESET}"
            echo -e "${YELLOW}Try 'make logs' to see what's happening${RESET}"
            exit 1
        fi

        echo ""
        echo -e "${DIM}Retrying in 5s... (${elapsed}s elapsed)${RESET}"
        sleep 5
        clear
    done
else
    echo ""
    if run_health_check; then
        echo ""
        echo -e "${GREEN}${BOLD}All services are healthy!${RESET}"
        exit 0
    else
        echo ""
        echo -e "${YELLOW}Some services are not healthy.${RESET}"
        echo -e "${DIM}Run 'make logs' to investigate or wait for services to start.${RESET}"
        exit 1
    fi
fi
