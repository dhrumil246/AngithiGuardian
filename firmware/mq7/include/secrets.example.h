#pragma once
// Copy to secrets.h and replace all placeholders for cloud operation.
#define NETWORK_ENABLED 1
static const char SSID[] = "";
static const char PASSWORD[] = "";
static const char ENDPOINT[] = "";
static const char CA[] = R"PEM(paste Amazon Root CA 1 here)PEM";
static const char CERT[] = R"PEM(paste device certificate here)PEM";
static const char KEY[] = R"PEM(paste device private key here)PEM";
