#pragma once
#include <stdbool.h>
void wifi_init_sta(const char *ssid, const char *pass);
bool wifi_is_connected(void);

