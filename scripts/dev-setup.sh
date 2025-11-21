#!/usr/bin/env bash
# ============================================================================
# ChronoForge Development Setup Script
# ============================================================================
# Run this once to set up your development environment
# Usage: ./scripts/dev-setup.sh or make setup
# ============================================================================

set -e

# Colors
CYAN='\033[36m'
GREEN='\033[32m'
YELLOW='\033[33m'
RED='\033[31m'
BOLD='\033[1m'
RESET='\033[0m'

# Get script directory and project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

echo -e "${BOLD}${CYAN}"
echo "╔═══════════════════════════════════════════════════════════════════════════╗"
echo "║                    ChronoForge Development Setup                          ║"
echo "╚═══════════════════════════════════════════════════════════════════════════╝"
echo -e "${RESET}"

cd "$ROOT_DIR"

# ============================================================================
# Check Prerequisites
# ============================================================================
echo -e "${CYAN}Checking prerequisites...${RESET}"

check_command() {
    if ! command -v "$1" &> /dev/null; then
        echo -e "${RED}Error: $1 is not installed.${RESET}"
        echo -e "Please install $1 and try again."
        exit 1
    fi
    echo -e "  ${GREEN}✓${RESET} $1 found"
}

check_command docker
check_command git
check_command poetry

# Check Docker Compose (v2)
if docker compose version &> /dev/null; then
    echo -e "  ${GREEN}✓${RESET} docker compose found"
else
    echo -e "${RED}Error: docker compose (v2) is not installed.${RESET}"
    echo -e "Please upgrade Docker to get Compose V2."
    exit 1
fi

# Check if Docker daemon is running
if ! docker info &> /dev/null; then
    echo -e "${RED}Error: Docker daemon is not running.${RESET}"
    echo -e "Please start Docker and try again."
    exit 1
fi
echo -e "  ${GREEN}✓${RESET} Docker daemon running"

echo ""

# ============================================================================
# Create .env file
# ============================================================================
echo -e "${CYAN}Setting up environment configuration...${RESET}"

if [ -f .env ]; then
    echo -e "  ${YELLOW}!${RESET} .env file already exists"
    read -p "  Overwrite with defaults? [y/N] " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo -e "  ${GREEN}✓${RESET} Keeping existing .env"
    else
        cp .env.example .env
        echo -e "  ${GREEN}✓${RESET} Created new .env from .env.example"
    fi
else
    cp .env.example .env
    echo -e "  ${GREEN}✓${RESET} Created .env from .env.example"
fi

# ============================================================================
# Create necessary directories
# ============================================================================
echo -e "${CYAN}Creating necessary directories...${RESET}"

mkdir -p docker/configs/lakefs
mkdir -p docker/configs/postgres
mkdir -p docker/configs/qdrant
mkdir -p docker/configs/temporal

echo -e "  ${GREEN}✓${RESET} Config directories created"

# ============================================================================
# Check for optional local development tools
# ============================================================================
echo ""
echo -e "${CYAN}Checking optional tools for local development...${RESET}"

check_optional() {
    if command -v "$1" &> /dev/null; then
        echo -e "  ${GREEN}✓${RESET} $1 found"
        return 0
    else
        echo -e "  ${YELLOW}!${RESET} $1 not found (optional)"
        return 1
    fi
}

check_optional python3
check_optional node
check_optional npm

# ============================================================================
# GitHub Token Notice
# ============================================================================
echo ""
echo -e "${YELLOW}${BOLD}Important: GitHub Token${RESET}"
echo -e "To ingest issues and PRs from GitHub, you need a personal access token."
echo -e "1. Go to: ${CYAN}https://github.com/settings/tokens${RESET}"
echo -e "2. Create a token with 'repo' scope (or 'public_repo' for public repos only)"
echo -e "3. Add it to your .env file: ${GREEN}GITHUB_TOKEN=your_token_here${RESET}"
echo ""

# ============================================================================
# LakeFS First-Time Setup Note
# ============================================================================
echo -e "${YELLOW}${BOLD}First-Time LakeFS Setup${RESET}"
echo -e "On first run, LakeFS needs initial configuration:"
echo -e "1. Open: ${CYAN}http://localhost:8000${RESET}"
echo -e "2. Create admin user with credentials shown on screen"
echo -e "3. Note down the access key and secret"
echo -e ""

# ============================================================================
# Final Instructions
# ============================================================================
echo -e "${GREEN}${BOLD}"
echo "╔═══════════════════════════════════════════════════════════════════════════╗"
echo "║                         Setup Complete!                                    ║"
echo "╚═══════════════════════════════════════════════════════════════════════════╝"
echo -e "${RESET}"
echo ""
echo -e "Next steps:"
echo -e "  ${GREEN}1.${RESET} Review/edit .env file (especially GITHUB_TOKEN)"
echo -e "  ${GREEN}2.${RESET} Run: ${CYAN}make install${RESET}  (install Python & Node dependencies)"
echo -e "  ${GREEN}3.${RESET} Run: ${CYAN}make dev${RESET}      (start all services)"
echo -e ""
echo -e "Available commands:"
echo -e "  ${CYAN}make install${RESET}  - Install all dependencies (creates venv, runs poetry)"
echo -e "  ${CYAN}make dev${RESET}      - Start entire dev environment"
echo -e "  ${CYAN}make down${RESET}     - Stop all services"
echo -e "  ${CYAN}make logs${RESET}     - View all logs"
echo -e "  ${CYAN}make health${RESET}   - Check service health"
echo -e "  ${CYAN}make help${RESET}     - See all available commands"
echo ""
