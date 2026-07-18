#!/bin/bash
# stop.sh — Khbit ga3 l-services
echo "Stopping all SIB services..."
docker compose --profile cdc down
docker compose down
echo "All services stopped."
