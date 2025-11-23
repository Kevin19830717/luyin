from vosk import Model, KaldiRecognizer
import json
import wave

# 加载模型
a1 = Model('vosk-model-small-cn-0.22')

# 打开音频文件
a2 = wave.open("C:\\Users\\Kevin\\Desktop\\_842.wav", "rb")

# 创建识别器
a3 = KaldiRecognizer(a1, a2.getframerate())
print('开始识别')

# 读取音频数据并进行识别
while True:
    data = a2.readframes(4000)
    if len(data) == 0:
        break
    if a3.AcceptWaveform(data):
        result = a3.Result()
        result_json = json.loads(result)
        if result_json['text']:
            print(f"识别结果: {result_json['text']}")

# 输出最终结果
final_result = a3.FinalResult()
final_result_json = json.loads(final_result)
if final_result_json['text']:
    print(f"最终识别结果: {final_result_json['text']}")

# 关闭音频文件
a2.close()
