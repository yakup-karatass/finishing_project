#!/usr/bin/env bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

NS3_DIR="${NS3_DIR:-${MANET_NS3_PATH:-$HOME/tools/ns-3.47}}"

CPP_DIR="$PROJECT_DIR/simulators/ns3/cpp"

SCRATCH_DIR="$NS3_DIR/scratch"

TARGET="${1:-manet-ipc}"


echo "========================================"
echo "MANET-Lab ns-3 Build System"
echo "========================================"

echo "Project: $PROJECT_DIR"
echo "ns-3: $NS3_DIR"
echo "Target: $TARGET"


if [ ! -x "$NS3_DIR/ns3" ]; then

    echo "ERROR: ns-3 executable not found"

    exit 1

fi


case "$TARGET" in

    manet-ipc|manet-routing-test|manet-mobility-test|manet-security-test|all)
        ;;

    *)
        echo "Invalid target: $TARGET"

        echo "Usage: $0 [manet-ipc|manet-routing-test|manet-mobility-test|manet-security-test|all]"

        exit 1
        ;;

esac


echo ""
echo "[1/3] Copying source files..."

cp "$CPP_DIR"/*.h "$SCRATCH_DIR/"

cp "$CPP_DIR"/*.cc "$SCRATCH_DIR/"


echo ""
echo "[2/3] Building..."

cd "$NS3_DIR"


if [ "$TARGET" = "all" ]; then

    ./ns3 build manet-ipc

    ./ns3 build manet-routing-test

    ./ns3 build manet-mobility-test

    ./ns3 build manet-security-test

else

    ./ns3 build "$TARGET"

fi


echo ""
echo "[3/3] Checking build output..."


check_executable()
{
    local target="$1"

    local executable="$NS3_DIR/build/scratch/ns3.47-${target}-default"

    if [ ! -x "$executable" ]; then

        echo "ERROR: Executable not found: $executable"

        exit 1

    fi

    ls -lh "$executable"
}


if [ "$TARGET" = "all" ]; then

    check_executable manet-ipc

    check_executable manet-routing-test

    check_executable manet-mobility-test

    check_executable manet-security-test

else

    check_executable "$TARGET"

fi


echo ""
echo "Build completed successfully."
