#ifndef __LCD_H__
#define __LCD_H__

#include <stdint.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "xl9555.h"
#include "spi.h"

#define LCD_NUM_WR      GPIO_NUM_40
#define LCD_NUM_CS      GPIO_NUM_21

#define LCD_WR(x)       do { gpio_set_level(LCD_NUM_WR, (x) ? 1 : 0); } while (0)
#define LCD_CS(x)       do { gpio_set_level(LCD_NUM_CS, (x) ? 1 : 0); } while (0)

#define LCD_PWR(x)      do { xl9555_pin_write(SLCD_PWR_IO, (x) ? 1 : 0); } while (0)
#define LCD_RST(x)      do { xl9555_pin_write(SLCD_RST_IO, (x) ? 1 : 0); } while (0)

#define WHITE           0xFFFF
#define BLACK           0x0000
#define BLUE            0x001F
#define RED             0xF800
#define MAGENTA         0xF81F
#define GREEN           0x07E0
#define CYAN            0x7FFF
#define YELLOW          0xFFE0

// 添加 lcd_self 结构体定义
typedef struct {
    uint16_t width;
    uint16_t height;
} lcd_obj_t;

extern lcd_obj_t lcd_self;

void lcd_init(void);
void lcd_clear(uint16_t color);
void lcd_fill(uint16_t xsta, uint16_t ysta, uint16_t xend, uint16_t yend, uint16_t color);
void lcd_draw_rectangle(uint16_t x1, uint16_t y1, uint16_t x2, uint16_t y2, uint16_t color);
void lcd_show_string(uint16_t x, uint16_t y, uint16_t width, uint16_t height, uint8_t size, char *p, uint16_t color);

#endif