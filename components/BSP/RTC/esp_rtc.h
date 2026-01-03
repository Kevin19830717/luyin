/**
 ****************************************************************************************************
 * @file        rtc.h
 * @author      正点原子团队(ALIENTEK)
 * @version     V1.0
 * @date        2023-08-26
 * @brief       RTC驱动代码
 ****************************************************************************************************
 */

#ifndef __ESP_RTC_H
#define __ESP_RTC_H

#include "driver/spi_master.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <sys/time.h>

typedef struct
{
    uint8_t hour;
    uint8_t min;
    uint8_t sec;
    uint16_t year;
    uint8_t  month;
    uint8_t  date;
    uint8_t  week;
} _calendar_obj;

extern _calendar_obj calendar;

void rtc_set_time(int year,int mon,int mday,int hour,int min,int sec);
void rtc_get_time(void);
uint8_t rtc_get_week(uint16_t year, uint8_t month, uint8_t day);

#endif

