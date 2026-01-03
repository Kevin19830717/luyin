/**
 ****************************************************************************************************
 * @file        adc1.c
 * @author      正点原子团队(ALIENTEK)
 * @version     V1.0
 * @date        2023-08-26
 * @brief       ADC驱动代码
 ****************************************************************************************************
 */

#include "adc1.h"

void adc_init(void)
{
    adc_digi_pattern_config_t adc1_digi_pattern_config;
    adc_digi_configuration_t adc1_init_config;
    
    adc1_digi_pattern_config.atten = ADC_ATTEN_DB_11;
    adc1_digi_pattern_config.channel = ADC_ADCX_CHY;
    adc1_digi_pattern_config.unit = ADC_UNIT_1;
    adc1_digi_pattern_config.bit_width = ADC_BITWIDTH_12;
    adc1_init_config.adc_pattern = &adc1_digi_pattern_config;
    adc_digi_controller_configure(&adc1_init_config);
}

uint32_t adc_get_result_average(uint32_t ch, uint32_t times)
{
    uint32_t temp_val = 0;
    uint8_t t;

    for (t = 0; t < times; t++)
    {
        temp_val += adc1_get_raw(ch);
        vTaskDelay(5);
    }

    return temp_val / times;
}

