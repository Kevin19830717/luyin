# 手机App API使用指南

本文档介绍了为手机app提供的简化API接口，无需复杂的token认证机制。

## API接口列表

### 1. 手机登录/注册 API

**接口地址：** `POST /api/mobile-login/`

**功能：** 用户登录或自动注册（如果用户不存在）

**请求参数：**
```json
{
    "username": "用户名",
    "password": "密码"
}
```

**响应示例：**

成功登录：
```json
{
    "success": true,
    "message": "登录成功",
    "user": {
        "id": 1,
        "username": "testuser",
        "created_at": "2025-07-21T15:00:00.000Z"
    }
}
```

新用户注册：
```json
{
    "success": true,
    "message": "注册成功",
    "user": {
        "id": 2,
        "username": "newuser",
        "created_at": "2025-07-21T15:00:00.000Z"
    }
}
```

### 2. 录音文件上传 API

**接口地址：** `POST /api/mobile-upload/`

**功能：** 上传录音文件并关联到用户

**请求方式：** multipart/form-data

**请求参数：**
- `username`: 用户名（字符串）
- `password`: 密码（字符串）
- `recording`: 录音文件（文件）

**支持的文件格式：** .wav, .mp3, .m4a, .aac

**响应示例：**

上传成功：
```json
{
    "success": true,
    "message": "文件上传成功",
    "recording": {
        "id": 123,
        "filename": "recording_20250721_150000.wav",
        "created_at": "2025-07-21T15:00:00.000Z",
        "duration": 30.5
    }
}
```

## 使用示例

### JavaScript/React Native 示例

#### 1. 用户登录
```javascript
const login = async (username, password) => {
    try {
        const response = await fetch('http://127.0.0.1:8000/api/mobile-login/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                username: username,
                password: password
            })
        });
        
        const data = await response.json();
        if (data.success) {
            console.log('登录成功:', data.user);
            return data.user;
        } else {
            console.error('登录失败:', data.message);
        }
    } catch (error) {
        console.error('网络错误:', error);
    }
};
```

#### 2. 上传录音文件
```javascript
const uploadRecording = async (username, password, audioFile) => {
    try {
        const formData = new FormData();
        formData.append('username', username);
        formData.append('password', password);
        formData.append('recording', audioFile);
        
        const response = await fetch('http://127.0.0.1:8000/api/mobile-upload/', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        if (data.success) {
            console.log('上传成功:', data.recording);
            return data.recording;
        } else {
            console.error('上传失败:', data.message);
        }
    } catch (error) {
        console.error('网络错误:', error);
    }
};
```

### Android 示例 (Java/Kotlin)

#### 使用 OkHttp 上传文件
```java
// Java 示例
OkHttpClient client = new OkHttpClient();

RequestBody requestBody = new MultipartBody.Builder()
    .setType(MultipartBody.FORM)
    .addFormDataPart("username", "your_username")
    .addFormDataPart("password", "your_password")
    .addFormDataPart("recording", "recording.wav", 
        RequestBody.create(MediaType.parse("audio/wav"), audioFile))
    .build();

Request request = new Request.Builder()
    .url("http://127.0.0.1:8000/api/mobile-upload/")
    .post(requestBody)
    .build();

client.newCall(request).enqueue(new Callback() {
    @Override
    public void onResponse(Call call, Response response) throws IOException {
        String responseBody = response.body().string();
        // 处理响应
    }
    
    @Override
    public void onFailure(Call call, IOException e) {
        // 处理错误
    }
});
```

## 错误处理

所有API都会返回统一的错误格式：
```json
{
    "success": false,
    "message": "错误描述信息"
}
```

常见错误：
- `用户名和密码不能为空`
- `密码错误`
- `用户不存在`
- `没有上传文件`
- `不支持的文件格式`
- `请求数据格式错误`

## 注意事项

1. **安全性**：当前API为测试版本，使用简化的认证方式，生产环境建议增加更严格的安全措施
2. **文件大小**：建议控制上传文件大小，避免过大文件影响性能
3. **网络超时**：建议设置合理的网络超时时间
4. **错误重试**：建议实现网络错误的重试机制

## 服务器地址

- 开发环境：`http://127.0.0.1:8000`
- 生产环境：根据实际部署地址修改

---

如有问题，请联系开发团队。