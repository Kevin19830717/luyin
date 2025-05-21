from zhipuai import ZhipuAI
import yinpinshibie
import asyncio
import os
# 初始化ZhipuAI客户端，填入你的API Key
client = ZhipuAI(api_key="f47784c60a6c4b11bae688d4a364606c.xPiOsywdhgb3sojb")
#
# # 同步调用示例
# def synchronous_call():
#     response = client.chat.completions.create(
#         model="GLM-4-Flash",
#         messages=[
#             {"role": "user", "content": "请帮我写一首关于春天的诗"}
#         ]
#     )
#     print(response)

# 流式输出示例
def streaming_output():
    response = client.chat.completions.create(
        model="GLM-4-Flash",
        messages=[
            {"role": "user", "content": "我名为鹤神，有个朋友叫李神，请你写一段文字说李神不如鹤神特别是在音乐方面，并提醒他下周请我喝瑞幸，我要发给他看"}
        ],
        stream=True
    )
    for chunk in response:
        print(chunk.choices[0].delta.content,end='')
#
# # 函数调用示例
# def function_call():
#     tools = [
#         {
#             "type": "function",
#             "function": {
#                 "name": "get_weather_info",
#                 "description": "获取指定城市的天气信息",
#                 "parameters": {
#                     "type": "object",
#                     "properties": {
#                         "city": {
#                             "type": "string",
#                             "description": "城市名称"
#                         }
#                     },
#                     "required": ["city"]
#                 }
#             }
#         }
#     ]
#     messages = [
#         {"role": "user", "content": "请帮我查询一下北京的天气"}
#     ]
#     response = client.chat.completions.create(
#         model="GLM-4-Flash",
#         messages=messages,
#         tools=tools,
#         tool_choice="auto"
#     )
#     print(response)
#
# # 异步调用及结果查询示例
# def asynchronous_call():
#     response = client.chat.asyncCompletions.create(
#         model="GLM-4-Flash",
#         messages=[
#             {"role": "user", "content": "请以科技为主题写一篇短文"}
#         ]
#     )
#     task_id = response.id
#     task_status = ''
#     get_cnt = 0
#     while task_status != 'SUCCESS' and task_status != 'FAILED' and get_cnt <= 40:
#         result_response = client.chat.asyncCompletions.retrieve_completion_result(id=task_id)
#         print(result_response)
#         task_status = result_response.task_status
#         import time
#         time.sleep(2)
#         get_cnt += 1



# 调用各个示例函数
if __name__ == "__main__":
    # synchronous_call()
    #streaming_output()
    # function_call()
    tts = yinpinshibie.Edge_TTS()
    put = asyncio.run(tts.test_to_speech("你好", "test.mp3"))
    os.system(f"start {put}")
