#!/bin/bash
# start.sh — Khdam ga3 l-core services (without CDC)
echo "Starting SIB Chatbot RH (7 core services)..."
docker compose up -d --build
echo ""
echo "Services started:"
docker compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
echo ""
echo "Frontend:  http://localhost:3000"
echo "Backend:   http://localhost:8000"
echo "Health:    http://localhost:8000/api/monitoring/health"
