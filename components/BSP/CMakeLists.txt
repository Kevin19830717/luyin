set(src_dirs
            IIC
            LCD
            LED
            SPI
            XL9555
            KEY
            24CXX
            ADC
            AP3216C
            QMA6100P
            ES8388
            I2S
            UART_AUDIO
            RTC)

set(include_dirs
            IIC
            LCD
            LED
            SPI
            XL9555
            KEY
            24CXX
            ADC
            AP3216C
            QMA6100P
            ES8388
            I2S
            UART_AUDIO
            RTC)

set(requires
            driver
            fatfs
            esp_adc
            newlib
            esp_timer)

set(priv_requires
            espressif__esp_audio_codec)

idf_component_register(SRC_DIRS ${src_dirs} INCLUDE_DIRS ${include_dirs} REQUIRES ${requires} PRIV_REQUIRES ${priv_requires})

component_compile_options(-ffast-math -O3 -Wno-error=format -Wno-format)
