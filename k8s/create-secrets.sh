#!/usr/bin/env bash
# Run once. Generates random passwords and stores them only in your cluster.
set -e
if kubectl get secret app-secrets >/dev/null 2>&1; then
  echo "app-secrets already exists, nothing to do"; exit 0
fi
PASS=$(openssl rand -hex 16)
kubectl create secret generic app-secrets \
  --from-literal=mongo-user=admin \
  --from-literal=mongo-password="$PASS" \
  --from-literal=mongo-url="mongodb://admin:$PASS@mongodb:27017/?authSource=admin" \
  --from-literal=jwt-secret="$(openssl rand -hex 32)"
