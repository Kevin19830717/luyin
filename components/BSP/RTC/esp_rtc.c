/**
 ****************************************************************************************************
 * @file        rtc.c
 * @author      正点原子团队(ALIENTEK)
 * @version     V1.0
 * @date        2023-08-26
 * @brief       RTC驱动代码
 ****************************************************************************************************
 */

#include "esp_rtc.h"

_calendar_obj calendar;

void rtc_set_time(int year,int mon,int mday,int hour,int min,int sec)
{
    struct tm datetime;
    datetime.tm_year = year - 1900;
    datetime.tm_mon = mon - 1;
    datetime.tm_mday = mday;
    datetime.tm_hour = hour;
    datetime.tm_min = min;
    datetime.tm_sec = sec;
    datetime.tm_isdst = -1;
    time_t second = mktime(&datetime);
    struct timeval val = { .tv_sec = second, .tv_usec = 0 };
    settimeofday(&val, NULL);
}

void rtc_get_time(void)
{
    struct tm *datetime;
    time_t second;
    time(&second);
    datetime = localtime(&second);

    calendar.hour = datetime->tm_hour;
    calendar.min = datetime->tm_min;
    calendar.sec = datetime->tm_sec;
    calendar.year = datetime->tm_year + 1900;
    calendar.month = datetime->tm_mon + 1;
    calendar.date = datetime->tm_mday;
    calendar.week = rtc_get_week(calendar.year, calendar.month, calendar.date);
}

uint8_t rtc_get_week(uint16_t year, uint8_t month, uint8_t day)
{
    uint8_t week = 0;

    if (month < 3)
    {
        month += 12;
        --year;
    }

    week = (day + 1 + 2 * month + 3 * (month + 1) / 5 + year + (year >> 2) - year / 100 + year / 400) % 7;
    return week;
}

