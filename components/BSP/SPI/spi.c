/**
 ****************************************************************************************************
 * @file        spi.c
 * @author      正点原子团队(ALIENTEK)
 * @version     V1.0
 * @date        2023-08-26
 * @brief       SPI驱动代码
 ****************************************************************************************************
 */

#include "spi.h"

/**
 * @brief       初始化SPI
 * @param       无
 * @retval      无
 */
void spi2_init(void)
{
    esp_err_t ret = 0;
    spi_bus_config_t spi_bus_conf = {0};

    spi_bus_conf.miso_io_num = SPI_MISO_GPIO_PIN;
    spi_bus_conf.mosi_io_num = SPI_MOSI_GPIO_PIN;
    spi_bus_conf.sclk_io_num = SPI_CLK_GPIO_PIN;
    spi_bus_conf.quadwp_io_num = -1;
    spi_bus_conf.quadhd_io_num = -1;
    spi_bus_conf.max_transfer_sz = 320 * 240;

    ret = spi_bus_initialize(SPI2_HOST, &spi_bus_conf, SPI_DMA_CH_AUTO);
    ESP_ERROR_CHECK(ret);
}

/**
 * @brief       SPI发送命令
 * @param       handle : SPI句柄
 * @param       cmd    : 要发送命令
 * @retval      无
 */
void spi2_write_cmd(spi_device_handle_t handle, uint8_t cmd)
{
    esp_err_t ret;
    spi_transaction_t t = {0};

    t.length = 8;
    t.tx_buffer = &cmd;
    ret = spi_device_polling_transmit(handle, &t);
    ESP_ERROR_CHECK(ret);
}

/**
 * @brief       SPI发送数据
 * @param       handle : SPI句柄
 * @param       data   : 要发送的数据
 * @param       len    : 要发送的数据长度
 * @retval      无
 */
void spi2_write_data(spi_device_handle_t handle, const uint8_t *data, int len)
{
    esp_err_t ret;
    spi_transaction_t t = {0};

    if (len == 0)
    {
        return;
    }

    t.length = len * 8;
    t.tx_buffer = data;
    ret = spi_device_polling_transmit(handle, &t);
    ESP_ERROR_CHECK(ret);
}

