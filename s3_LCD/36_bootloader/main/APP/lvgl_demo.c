/**
 ****************************************************************************************************
 * @file        lvgl_demo.c
 * @author      正点原子团队(ALIENTEK)
 * @version     V1.0
 * @date        2023-12-01
 * @brief       LVGL V8移植 实验
 * @license     Copyright (c) 2020-2032, 广州市星翼电子科技有限公司
 ****************************************************************************************************
 * @attention
 *
 * 实验平台:正点原子 ESP32-S3 开发板
 * 在线视频:www.yuanzige.com
 * 技术论坛:www.openedv.com
 * 公司网址:www.alientek.com
 * 购买地址:openedv.taobao.com
 *
 ****************************************************************************************************
 */

#include "lvgl.h"                           // LVGL头文件
#include "lcd.h"                            // LCD驱动头文件
#include "demos/lv_demos.h"
#include "app_ui.h"
#include "image.h"
#include "sdmmc_cmd.h"
#include <stdio.h>
#include "driver/uart.h" // 串口驱动
#include "string.h"      // 字符串处理

LV_FONT_DECLARE(my_font_7000);

/* 2. 定义全局变量 */
lv_obj_t *label_dynamic = NULL; // 用于显示的标签
char dynamic_buffer[256];       // 文本缓存区

void show_chinese_text(void)
{
    static lv_style_t style_zh;
    lv_style_init(&style_zh);
    lv_style_set_text_font(&style_zh, &my_font_7000);
    lv_style_set_text_color(&style_zh, lv_color_black()); // 设为黑色，因为背景是白的

    lv_obj_t *label = lv_label_create(lv_scr_act());
    lv_obj_add_style(label, &style_zh, 0);
    lv_label_set_text(label, "你好世界\n温度: 25℃"); // 显示中文文本
    lv_obj_center(label);
}

lv_indev_t *indev_keypad;   /* 按键组 */
uint32_t back_act_key = 0;  /* 返回主界面按键 */
uint8_t sd_check_en = 0;    /* sd卡检测标志 */
uint8_t decode_en = ESP_OK; /* 图片解码后才能退出 */
SemaphoreHandle_t xGuiSemaphore;

/* 函数声明 */
static void lvgl_disp_flush_cb(lv_disp_drv_t *drv, const lv_area_t *area, lv_color_t *color_map);
static void keypad_init(void);
static void keypad_read(lv_indev_drv_t *indev_drv, lv_indev_data_t *data);
static uint32_t keypad_get_key(void);
void lv_port_indev_init(void);
void increase_lvgl_tick(void *arg);
void lv_port_disp_init(void);

/* WATCH 任务 配置
 * 包括: 任务句柄 任务优先级 堆栈大小 创建任务
 */
#define WATCH_PRIO 1            /* 任务优先级 */
#define WATCH_STK_SIZE 5 * 1024 /* 任务堆栈大小 */
TaskHandle_t WATCHTask_Handler; /* 任务句柄 */
void watch(void *pvParameters); /* 任务函数 */

SemaphoreHandle_t BinarySemaphore; /* 二值信号量句柄 */

/**
 * @brief       watch
 * @param       pvParameters : 传入参数(未用到)
 * @retval      无
 */
void watch(void *pvParameters)
{
    pvParameters = pvParameters;

    while (1)
    {
        LED_TOGGLE();

        vTaskDelay(500);
    }
}

/**
 * @brief       lvgl_demo入口函数
 * @param       无
 * @retval      无
 */
void lvgl_demo(void)
{
    while (images_init()) /* 初始化图片库 */
    {
        while (sd_spi_init()) /* 检测不到SD卡 */
        {
            lcd_show_string(30, 50, 200, 16, 16, "SD Card Failed!", RED);
            vTaskDelay(200);
            lcd_show_string(30, 50, 200, 16, 16, "               ", WHITE);
            vTaskDelay(200);
        }

        sd_check_en = 1; /* 检测SD卡 */

        lcd_show_string(30, 50, 200, 16, 16, "image Error!", RED);
        images_update_image(30, 90, 16, (uint8_t *)"0:", RED);
        vTaskDelay(1000);
        lcd_clear(WHITE);
    }

    if (xl9555_key_scan(0) == KEY3_PRES)
    {
        images_update_image(30, 90, 16, (uint8_t *)"0:", RED);
    }

    /* 创建二值信号量 */
    BinarySemaphore = xSemaphoreCreateBinary();
    xGuiSemaphore = xSemaphoreCreateMutex();

    if (WATCHTask_Handler == NULL)
    {
        /* 创建WATCH任务 */
        xTaskCreatePinnedToCore((TaskFunction_t)watch,              /* 任务函数 */
                                (const char *)"watch",              /* 任务名称 */
                                (uint16_t)WATCH_STK_SIZE,           /* 任务堆栈大小 */
                                (void *)NULL,                       /* 传入给任务函数的参数 */
                                (UBaseType_t)WATCH_PRIO,            /* 任务优先级 */
                                (TaskHandle_t *)&WATCHTask_Handler, /* 任务句柄 */
                                (BaseType_t)1);                     /* 该任务哪个内核运行 */
    }

    lv_init();            /* 初始化LVGL图形库 */
    lv_port_disp_init();  /* lvgl显示接口初始化,放在lv_init()的后面 */
    lv_port_indev_init(); /* lvgl输入接口初始化,放在lv_init()的后面 */

    /* 为LVGL提供时基单元 */
    const esp_timer_create_args_t lvgl_tick_timer_args = {
        .callback = &increase_lvgl_tick,
        .name = "lvgl_tick"};
    esp_timer_handle_t lvgl_tick_timer = NULL;
    ESP_ERROR_CHECK(esp_timer_create(&lvgl_tick_timer_args, &lvgl_tick_timer));
    ESP_ERROR_CHECK(esp_timer_start_periodic(lvgl_tick_timer, 1 * 1000));

    lv_load_main_window();

    while (1)
    {
        if (pdTRUE == xSemaphoreTake(xGuiSemaphore, portMAX_DELAY))
        {
            lv_timer_handler();
            xSemaphoreGive(xGuiSemaphore);
        }

        vTaskDelay(pdMS_TO_TICKS(5)); /* 延时5毫秒 */
    }
}

/**
 * @brief       lvgl_demo入口函数 (修正版)
 * @param       无
 * @retval      无
 */

/**
 * @brief       初始化并注册显示设备
 * @param       无
 * @retval      无
 */
void lv_port_disp_init(void)
{
    void *buf1 = NULL;
    void *buf2 = NULL;

    /* 初始化显示设备LCD */

    /*-----------------------------
     * 创建一个绘图缓冲区
     *----------------------------*/
    /**
     * LVGL 需要一个缓冲区用来绘制小部件
     * 随后，这个缓冲区的内容会通过显示设备的 'flush_cb'(显示设备刷新函数) 复制到显示设备上
     * 这个缓冲区的大小需要大于显示设备一行的大小
     *
     * 这里有3种缓冲配置:
     * 1. 单缓冲区:
     *      LVGL 会将显示设备的内容绘制到这里，并将他写入显示设备。
     *
     * 2. 双缓冲区:
     *      LVGL 会将显示设备的内容绘制到其中一个缓冲区，并将他写入显示设备。
     *      需要使用 DMA 将要显示在显示设备的内容写入缓冲区。
     *      当数据从第一个缓冲区发送时，它将使 LVGL 能够将屏幕的下一部分绘制到另一个缓冲区。
     *      这样使得渲染和刷新可以并行执行。
     *
     * 3. 全尺寸双缓冲区
     *      设置两个屏幕大小的全尺寸缓冲区，并且设置 disp_drv.full_refresh = 1。
     *      这样，LVGL将始终以 'flush_cb' 的形式提供整个渲染屏幕，您只需更改帧缓冲区的地址。
     */
    /* 创建一个绘图缓冲区 */
    buf1 = heap_caps_malloc(lcd_self.width * 10 * sizeof(lv_color_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);

    /* 初始化显示缓冲区 */
    static lv_disp_draw_buf_t disp_buf;                                /* 保存显示缓冲区信息的结构体 */
    lv_disp_draw_buf_init(&disp_buf, buf1, NULL, lcd_self.width * 10); /* 初始化显示缓冲区 */

    /* 在LVGL中注册显示设备 */
    static lv_disp_drv_t disp_drv; /* 显示设备的描述符(HAL要注册的显示驱动程序、与显示交互并处理与图形相关的结构体、回调函数) */
    lv_disp_drv_init(&disp_drv);   /* 初始化显示设备 */

    /* 设置显示设备的分辨率
     * 这里为了适配正点原子的多款屏幕，采用了动态获取的方式，
     * 在实际项目中，通常所使用的屏幕大小是固定的，因此可以直接设置为屏幕的大小
     */
    disp_drv.hor_res = lcd_self.width;
    disp_drv.ver_res = lcd_self.height;

    /* 用来将缓冲区的内容复制到显示设备 */
    disp_drv.flush_cb = lvgl_disp_flush_cb;

    /* 设置显示缓冲区 */
    disp_drv.draw_buf = &disp_buf;

    /* 注册显示设备 */
    lv_disp_drv_register(&disp_drv);
}

/**
 * @brief    将内部缓冲区的内容刷新到显示屏上的特定区域
 * @note     可以使用 DMA 或者任何硬件在后台加速执行这个操作
 *           但是，需要在刷新完成后调用函数 'lv_disp_flush_ready()'
 * @param    disp_drv : 显示设备
 * @param    area : 要刷新的区域，包含了填充矩形的对角坐标
 * @param    color_map : 颜色数组
 * @retval   无
 */
static void lvgl_disp_flush_cb(lv_disp_drv_t *drv, const lv_area_t *area, lv_color_t *color_map)
{
    lcd_color_fill(area->x1, area->y1, area->x2, area->y2, (uint16_t *)color_map);
    /* 重要!!! 通知图形库，已经刷新完毕了 */
    lv_disp_flush_ready(drv);
}

/**
 * @brief       告诉LVGL运行时间
 * @param       arg : 传入参数(未用到)
 * @retval      无
 */
void increase_lvgl_tick(void *arg)
{
    /* 告诉LVGL已经过了多少毫秒 */
    lv_tick_inc(1);
}

/**
 * @brief       初始化并注册输入设备
 * @param       无
 * @retval      无
 */
void lv_port_indev_init(void)
{
    static lv_indev_drv_t indev_drv;

    /* 初始化按键驱动 */
    keypad_init();

    /* 注册键盘输入设备 */
    lv_indev_drv_init(&indev_drv);
    indev_drv.type = LV_INDEV_TYPE_KEYPAD;
    indev_drv.read_cb = keypad_read;
    indev_keypad = lv_indev_drv_register(&indev_drv);
}

/**
 * @brief       初始化键盘
 * @param       无
 * @retval      无
 */
static void keypad_init(void)
{
}

uint32_t g_last_key = 0;

/**
 * @brief       图形库的键盘读取回调函数
 * @param       indev_drv : 键盘设备
 *   @arg       data      : 输入设备数据结构体
 * @retval      无
 */
static void keypad_read(lv_indev_drv_t *indev_drv, lv_indev_data_t *data)
{
    /* 获取按键是否被按下，并保存键值 */
    uint32_t act_key = keypad_get_key();

    if (act_key != 0)
    {
        data->state = LV_INDEV_STATE_PR;

        /* 将键值转换成 LVGL 的控制字符 */
        switch (act_key)
        {
        case KEY0_PRES:
            act_key = LV_KEY_NEXT;
            break;

        case KEY1_PRES:
            act_key = KEY1_PRES;
            back_act_key = KEY1_PRES;
            break;

        case KEY2_PRES:
            act_key = LV_KEY_PREV;
            break;

        case KEY3_PRES:
            act_key = LV_KEY_ENTER;
            break;
        }

        g_last_key = act_key;
    }
    else
    {
        data->state = LV_INDEV_STATE_REL;
        g_last_key = 0;
    }

    if (back_act_key == KEY1_PRES && decode_en == ESP_OK)
    {
        if (app_obj_general.current_parent != NULL || app_obj_general.del_parent != NULL)
        {
            app_obj_general.Function();
        }

        back_act_key = 0;
    }

    data->key = g_last_key;
}

/**
 * @brief       获取当前正在按下的按键
 * @param       无
 * @retval      0 : 按键没有被按下
 */
static uint32_t keypad_get_key(void)
{
    return xl9555_key_scan(0);
}

/* ========================================================================
 *  【新增功能区域】 3500字库动态中文显示 (追加代码)
 *   说明：这是一个独立的入口函数，不依赖原来的 SD 卡检测逻辑
 * ======================================================================== */

/* 3. 创建新界面的函数 */
void create_new_chinese_ui(void)
{
    // --- 定义样式 ---
    static lv_style_t style_new;
    lv_style_init(&style_new);
    lv_style_set_text_font(&style_new, &my_font_7000);     // 使用7000字库
    lv_style_set_text_color(&style_new, lv_color_black()); // 黑色字体
    lv_style_set_text_line_space(&style_new, 12);          // 行间距加大

    // --- 创建 Label ---
    label_dynamic = lv_label_create(lv_scr_act());
    lv_obj_add_style(label_dynamic, &style_new, 0);

    // 设置自动换行和宽度
    lv_label_set_long_mode(label_dynamic, LV_LABEL_LONG_WRAP);
    lv_obj_set_width(label_dynamic, 220);
    lv_obj_align(label_dynamic, LV_ALIGN_CENTER, 0, 0); // 屏幕居中

    // 初始显示
    lv_label_set_text(label_dynamic, "系统初始化完成...\n准备运行...");
}

/* 4. 【新的入口函数】 (替代 lvgl_demo，请在 main.c 中调用这个) */
void app_new_test_start(void)
{
    /* --- A. 复用文件上方已有的底层初始化 --- */
    lv_init();            // LVGL核心
    lv_port_disp_init();  // 复用原有的屏幕驱动
    lv_port_indev_init(); // 复用原有的按键驱动

    /* --- B. 注册定时器 (必须有，否则画面静止) --- */
    const esp_timer_create_args_t lvgl_tick_timer_args = {
        .callback = &increase_lvgl_tick, // 复用原有的回调函数
        .name = "lvgl_tick"};
    esp_timer_handle_t lvgl_tick_timer = NULL;
    ESP_ERROR_CHECK(esp_timer_create(&lvgl_tick_timer_args, &lvgl_tick_timer));
    ESP_ERROR_CHECK(esp_timer_start_periodic(lvgl_tick_timer, 1 * 1000));

    /* --- C. 创建你的新界面 --- */
    create_new_chinese_ui();

    int step_count = 0;

    /* --- D. 进入主循环 --- */
    while (1)
    {
        step_count++;

        // 动态改变文字内容 (3500字库支持大部分汉字)
        if (step_count % 5 == 0)
        {
            sprintf(dynamic_buffer, "运行状态: 正常\n已运行: %d 秒\n内存占用: 24%%", step_count);
        }
        else if (step_count % 5 == 1)
        {
            sprintf(dynamic_buffer, "注意: 温度传感器数值跳变!\n当前: 38.5℃");
        }
        else if (step_count % 5 == 2)
        {
            sprintf(dynamic_buffer, "网络: WiFi 已连接\n信号强度: -65dBm\nIP: 192.168.0.105");
        }
        else if (step_count % 5 == 3)
        {
            sprintf(dynamic_buffer, "文件系统:\n检测到 SD 卡\n容量: 16GB\n剩余: 12GB");
        }
        else
        {
            sprintf(dynamic_buffer, "古诗测试:\n白日依山尽，\n黄河入海流。\n欲穷千里目，\n更上一层楼。");
        }

        // 刷新显示
        if (label_dynamic)
        {
            lv_label_set_text(label_dynamic, dynamic_buffer);
        }

        // LVGL 事务处理
        lv_task_handler();

        // 延时 2 秒，方便看清文字
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
}

/* ========================================================================
 *  【串口动态显示功能】
 *   说明：监听 UART0 (USB串口)，接收到什么就显示什么
 * ======================================================================== */

// 定义全局变量
lv_obj_t *label_serial = NULL;
#define RX_BUF_SIZE 1024
uint8_t rx_buffer[RX_BUF_SIZE]; // 接收缓冲区

/* 初始化串口 UART0 */
void init_uart(void)
{
    const uart_config_t uart_config = {
        .baud_rate = 115200, // 波特率 (电脑串口助手也要选这个!)
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };

    // 安装驱动 (使用默认的 TX/RX 引脚，即 USB 串口)
    uart_driver_install(UART_NUM_0, RX_BUF_SIZE * 2, 0, 0, NULL, 0);
    uart_param_config(UART_NUM_0, &uart_config);
}

/* 创建界面 */
void create_serial_ui(void)
{
    static lv_style_t style_serial;
    lv_style_init(&style_serial);
    lv_style_set_text_font(&style_serial, &my_font_7000); // 使用7000字库
    lv_style_set_text_color(&style_serial, lv_color_black());
    lv_style_set_text_line_space(&style_serial, 8);

    label_serial = lv_label_create(lv_scr_act());
    lv_obj_add_style(label_serial, &style_serial, 0);

    lv_label_set_long_mode(label_serial, LV_LABEL_LONG_WRAP); // 自动换行
    lv_obj_set_width(label_serial, 230);
    lv_obj_align(label_serial, LV_ALIGN_CENTER, 0, 0);

    lv_label_set_text(label_serial, "等待串口数据...\n请使用串口助手发送中文\n(记得选 UTF-8 编码)");
}

/* 🔴 新的主程序入口 (在 main.c 调用这个) */
void app_serial_demo(void)
{
    // 1. 初始化
    lv_init();
    lv_port_disp_init();
    lv_port_indev_init();
    init_uart(); // <--- 初始化串口

    // 2. 注册定时器
    const esp_timer_create_args_t lvgl_tick_timer_args = {
        .callback = &increase_lvgl_tick, .name = "lvgl_tick"};
    esp_timer_handle_t lvgl_tick_timer = NULL;
    ESP_ERROR_CHECK(esp_timer_create(&lvgl_tick_timer_args, &lvgl_tick_timer));
    ESP_ERROR_CHECK(esp_timer_start_periodic(lvgl_tick_timer, 1 * 1000));

    // 3. 创建界面
    create_serial_ui();

    // 4. 主循环
    while (1)
    {
        // --- 核心：读取串口数据 ---
        // timeout 设为 10ms，非阻塞，不会卡死界面
        int len = uart_read_bytes(UART_NUM_0, rx_buffer, RX_BUF_SIZE - 1, 10 / portTICK_PERIOD_MS);

        if (len > 0)
        {
            // 收到了数据！
            rx_buffer[len] = '\0'; // 添加字符串结束符

            // 更新到屏幕
            if (label_serial)
            {
                // 这里直接把接收到的数据 buffer 丢给 LVGL
                lv_label_set_text(label_serial, (char *)rx_buffer);
            }

            // 顺便把收到的数据回传给电脑，方便调试
            uart_write_bytes(UART_NUM_0, (const char *)rx_buffer, len);
        }

        lv_task_handler();
        vTaskDelay(pdMS_TO_TICKS(10)); // 这里的延时要短一点，提高响应速度
    }
}
