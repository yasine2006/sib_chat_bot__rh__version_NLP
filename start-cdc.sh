#!/bin/bash
# start-cdc.sh — Khdam ga3 shyta m3a CDC (Kafka + Debezium + Embedding)
echo "Starting SIB Chatbot RH with CDC (11 services)..."
docker compose --profile cdc up -d --build
echo ""
echo "Services started:"
docker compose --profile cdc ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
echo ""
echo "Frontend:  http://localhost:3000"
echo "Backend:   http://localhost:8000"
echo "Kafka:     http://localhost:29092"
echo "Debezium:  http://localhost:8083"
echo "Health:    http://localhost:8000/api/monitoring/health"
