import paho.mqtt.client as mqtt
import time
import sys

# 配置
BROKER_IP = "120.237.20.252"
BROKER_PORT = 7777
TOPIC_PCM = "audio/pcm"  # PCM数据主题
TOPIC_TEST = "device/data"  # 测试消息主题


def on_connect(client, userdata, flags, rc):
    """连接回调"""
    print(f"Connected to {BROKER_IP}:{BROKER_PORT}")


def on_publish(client, userdata, mid):
    """发布回调"""
    print(f"Message published (MID: {mid})")


def main():
    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_publish = on_publish

    try:
        client.connect(BROKER_IP, BROKER_PORT)
        client.loop_start()

        while True:
            print("\n--- MQTT Test Client ---")
            print("1. Send PCM test data (simulated)")
            print("2. Send text test message")
            print("3. Exit")
            choice = input("Select option: ")

            if choice == "1":
                # 发送模拟的PCM数据（16000Hz, 16-bit, 单声道）
                pcm_data = bytes([i % 256 for i in range(1024)])  # 模拟1024字节PCM
                client.publish(TOPIC_PCM, pcm_data)
                print(f"Sent {len(pcm_data)} bytes PCM data to {TOPIC_PCM}")

            elif choice == "2":
                # 发送文本测试消息
                test_msg = input("Enter test message: ")
                client.publish(TOPIC_TEST, test_msg.encode('utf-8'))
                print(f"Sent test message to {TOPIC_TEST}")

            elif choice == "3":
                break

            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\nClient stopped by user")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()