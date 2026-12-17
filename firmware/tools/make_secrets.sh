#!/usr/bin/env bash
# Writes include/secrets.h (git-ignored) for one room device.
# Usage: tools/make_secrets.sh <thing-name> <cert.pem> <private.key>
# Get the cert and key from "Register a room device" in backend/README.md.
set -euo pipefail
cd "$(dirname "$0")/.."
thing=$1 cert=$2 key=$3
host=$(aws iot describe-endpoint --endpoint-type iot:Data-ATS --query endpointAddress --output text)
ca=$(curl -fsS https://www.amazontrust.com/repository/AmazonRootCA1.pem)
{
  echo '#pragma once'
  echo "#define THING_NAME \"$thing\""
  echo "#define MQTT_HOST \"$host\""
  printf 'static const char AWS_ROOT_CA[] = R"(%s)";\n' "$ca"
  printf 'static const char DEVICE_CERT[] = R"(%s)";\n' "$(cat "$cert")"
  printf 'static const char DEVICE_KEY[] = R"(%s)";\n' "$(cat "$key")"
} > include/secrets.h
echo "Wrote include/secrets.h for $thing at $host"
