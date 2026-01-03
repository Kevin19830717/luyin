#include "lcd.h"

typedef struct
{
    uint8_t cmd;
    uint8_t data[16];
    uint8_t databytes;
} lcd_init_cmd_t;

static spi_device_handle_t s_lcd_handle;
static uint16_t s_width = 320;
static uint16_t s_height = 240;

// 定义 lcd_self 全局变量
lcd_obj_t lcd_self = {
    .width = 320,
    .height = 240
};

static void lcd_write_cmd(uint8_t cmd)
{
    LCD_WR(0);
    spi2_write_cmd(s_lcd_handle, cmd);
}

static void lcd_write_data(const uint8_t *data, int len)
{
    if (len <= 0)
    {
        return;
    }

    LCD_WR(1);
    spi2_write_data(s_lcd_handle, data, len);
}

static void lcd_write_data16(uint16_t data)
{
    uint8_t buf[2];

    buf[0] = (uint8_t)(data >> 8);
    buf[1] = (uint8_t)(data & 0xFF);
    lcd_write_data(buf, 2);
}

static void lcd_set_window(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1)
{
    uint8_t buf[4];

    buf[0] = (uint8_t)(x0 >> 8);
    buf[1] = (uint8_t)(x0 & 0xFF);
    buf[2] = (uint8_t)(x1 >> 8);
    buf[3] = (uint8_t)(x1 & 0xFF);
    lcd_write_cmd(0x2A);
    lcd_write_data(buf, 4);

    buf[0] = (uint8_t)(y0 >> 8);
    buf[1] = (uint8_t)(y0 & 0xFF);
    buf[2] = (uint8_t)(y1 >> 8);
    buf[3] = (uint8_t)(y1 & 0xFF);
    lcd_write_cmd(0x2B);
    lcd_write_data(buf, 4);

    lcd_write_cmd(0x2C);
}

static void lcd_reset(void)
{
    LCD_RST(0);
    vTaskDelay(pdMS_TO_TICKS(100));
    LCD_RST(1);
    vTaskDelay(pdMS_TO_TICKS(100));
}

void lcd_init(void)
{
    esp_err_t ret;
    spi_device_interface_config_t devcfg = {
        .clock_speed_hz = 60 * 1000 * 1000,
        .mode = 0,
        .spics_io_num = LCD_NUM_CS,
        .queue_size = 7,
    };

    gpio_config_t io_conf = {0};

    io_conf.intr_type = GPIO_INTR_DISABLE;
    io_conf.mode = GPIO_MODE_OUTPUT;
    io_conf.pin_bit_mask = 1ull << LCD_NUM_WR;
    io_conf.pull_down_en = GPIO_PULLDOWN_DISABLE;
    io_conf.pull_up_en = GPIO_PULLUP_ENABLE;
    gpio_config(&io_conf);

    ret = spi_bus_add_device(SPI2_HOST, &devcfg, &s_lcd_handle);
    ESP_ERROR_CHECK(ret);

    lcd_reset();

    lcd_init_cmd_t ili_init_cmds[] = {
        {0x11, {0}, 0x80},
        {0x36, {0x00}, 1},
        {0x3A, {0x65}, 1},
        {0x21, {0}, 0x80},
        {0x29, {0}, 0x80},
        {0, {0}, 0xFF},
    };

    int cmd = 0;

    while (ili_init_cmds[cmd].databytes != 0xFF)
    {
        lcd_write_cmd(ili_init_cmds[cmd].cmd);
        lcd_write_data(ili_init_cmds[cmd].data, ili_init_cmds[cmd].databytes & 0x1F);

        if (ili_init_cmds[cmd].databytes & 0x80)
        {
            vTaskDelay(pdMS_TO_TICKS(120));
        }

        cmd++;
    }

    LCD_PWR(1);
    lcd_clear(WHITE);
}

void lcd_clear(uint16_t color)
{
    uint32_t total = (uint32_t)s_width * s_height;
    uint8_t buf[64];
    uint32_t i;

    for (i = 0; i < sizeof(buf) / 2; i++)
    {
        buf[2 * i] = (uint8_t)(color >> 8);
        buf[2 * i + 1] = (uint8_t)(color & 0xFF);
    }

    lcd_set_window(0, 0, s_width - 1, s_height - 1);

    while (total > 0)
    {
        uint32_t pixels = sizeof(buf) / 2;

        if (pixels > total)
        {
            pixels = total;
        }

        lcd_write_data(buf, (int)(pixels * 2));
        total -= pixels;
    }
}

// 添加缺失的函数实现
void lcd_fill(uint16_t xsta, uint16_t ysta, uint16_t xend, uint16_t yend, uint16_t color)
{
    uint32_t width = xend - xsta + 1;
    uint32_t height = yend - ysta + 1;
    uint32_t total = width * height;
    uint8_t buf[64];
    uint32_t i;

    for (i = 0; i < sizeof(buf) / 2; i++)
    {
        buf[2 * i] = (uint8_t)(color >> 8);
        buf[2 * i + 1] = (uint8_t)(color & 0xFF);
    }

    lcd_set_window(xsta, ysta, xend, yend);

    while (total > 0)
    {
        uint32_t pixels = sizeof(buf) / 2;

        if (pixels > total)
        {
            pixels = total;
        }

        lcd_write_data(buf, (int)(pixels * 2));
        total -= pixels;
    }
}

void lcd_draw_rectangle(uint16_t x1, uint16_t y1, uint16_t x2, uint16_t y2, uint16_t color)
{
    lcd_fill(x1, y1, x2, y1 + 1, color);         // 上边
    lcd_fill(x1, y2, x2, y2 + 1, color);         // 下边
    lcd_fill(x1, y1 + 2, x1 + 1, y2, color);     // 左边
    lcd_fill(x2, y1 + 2, x2 + 1, y2, color);     // 右边
}

// 简单的字符显示函数，实际实现可能需要根据具体需求调整
void lcd_show_string(uint16_t x, uint16_t y, uint16_t width, uint16_t height, uint8_t size, char *p, uint16_t color)
{
    // 这里只做简单实现，实际项目中可能需要完整的字体渲染函数
    // 为了使程序能编译通过，我们提供一个空实现
    // 在实际项目中，需要实现完整的字符显示功能
    (void)x;
    (void)y;
    (void)width;
    (void)height;
    (void)size;
    (void)p;
    (void)color;
}