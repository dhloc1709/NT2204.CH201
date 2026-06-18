#!/bin/bash
# Deploy các function lên OpenFaaS bằng cách tạo trực tiếp K8s Deployment + Service
# Bypass gateway bug (HTTP 000 khi auth)
# Ref: https://docs.openfaas.com/deployment/kubernetes/

set -e
NAMESPACE="openfaas-fn"

for fn in fn-light fn-medium fn-heavy; do
  echo "=== Deploying $fn ==="

  # Tạo Deployment
  kubectl -n $NAMESPACE create deployment $fn \
    --image=$fn:latest \
    --port=8080 \
    --dry-run=client -o yaml | \
  kubectl apply -f -

  # Patch với labels và annotations của OpenFaaS
  kubectl -n $NAMESPACE patch deployment $fn -p '{
    "metadata": {
      "labels": {
        "faas_function": "'$fn'"
      }
    },
    "spec": {
      "template": {
        "metadata": {
          "labels": {
            "faas_function": "'$fn'"
          },
          "annotations": {
            "prometheus.io.scrape": "true",
            "prometheus.io.port": "8082"
          }
        }
      }
    }
  }'

  # Tạo Service
  kubectl -n $NAMESPACE create service clusterip $fn \
    --tcp=8080:8080 \
    --dry-run=client -o yaml | \
  kubectl apply -f -

  # Patch service labels
  kubectl -n $NAMESPACE label service $fn faas_function=$fn --overwrite

  echo "Done: $fn"
  echo ""
done

echo "=== All functions deployed ==="
kubectl -n $NAMESPACE get pods,svc
