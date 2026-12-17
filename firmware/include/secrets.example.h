#pragma once
// Template. Make the real include/secrets.h (git-ignored) with tools/make_secrets.sh.
// With this file the device still protects the room; it just never reaches AWS.
#define THING_NAME "sharma-papa"
#define MQTT_HOST "example-ats.iot.ap-south-1.amazonaws.com"
static const char AWS_ROOT_CA[] = "";
static const char DEVICE_CERT[] = "";
static const char DEVICE_KEY[] = "";
