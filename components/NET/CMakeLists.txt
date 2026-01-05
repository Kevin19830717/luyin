set(src_dirs
            .
)

set(include_dirs
            .
)

set(requires
            esp_netif
            esp_wifi
            lwip
            esp_event
)

idf_component_register(SRC_DIRS ${src_dirs} INCLUDE_DIRS ${include_dirs} REQUIRES ${requires})

