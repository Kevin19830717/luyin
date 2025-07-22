# 录音机AI助手 - 手机端API使用指南

## 概述

本文档提供了录音机AI助手应用的手机端API接口说明，帮助开发者快速集成移动应用与服务端的通信功能。API采用RESTful风格设计，支持用户认证、录音文件上传和管理等核心功能。

## API基础信息

- **基础URL**: `http://your-server-address:8000`
- **认证方式**: 用户名/密码认证
- **数据格式**: JSON / multipart form-data
- **字符编码**: UTF-8

## 核心API接口

### 1. 用户登录/注册

**请求地址**: `POST /api/mobile-login/`

**功能描述**: 用户登录或自动注册（首次登录时）

**请求参数**:
```json
{
    "username": "用户名",
    "password": "密码"
}
```

**响应示例**:
```json
{
    "success": true,
    "message": "登录成功",
    "user": {
        "id": 17,
        "username": "mobile_user",
        "created_at": "2025-07-25T10:30:00.000Z"
    }
}
```

### 2. 录音文件上传

**请求地址**: `POST /api/mobile-upload/`

**功能描述**: 上传录音文件并关联到用户账户

**请求格式**: `multipart/form-data`

**请求参数**:
- `username`: 用户名（必填）
- `password`: 密码（必填）
- `recording`: 录音文件（必填，文件对象）
- `filename`: 原始文件名（必填，包含扩展名）

**支持的文件格式**: `.wav`, `.mp3`, `.m4a`, `.aac`

**响应示例**:
```json
{
    "success": true,
    "message": "文件上传成功",
    "recording": {
        "id": 42,
        "filename": "会议记录.wav",
        "created_at": "2025-07-25T14:15:30.000Z",
        "duration": "01:25"
    }
}
```

**特别说明**:
- 系统会完全保留客户端提供的原始文件名
- 如遇同名文件，系统会自动添加数字后缀（如 `会议记录_1.wav`）
- 文件大小建议控制在10MB以内，以保证上传速度和服务器性能

## 客户端集成示例

### Android (Kotlin + Retrofit)

```kotlin
// API接口定义
interface RecordingApiService {
    @Multipart
    @POST("api/mobile-upload/")
    suspend fun uploadRecording(
        @Part("username") username: RequestBody,
        @Part("password") password: RequestBody,
        @Part("filename") filename: RequestBody,
        @Part recording: MultipartBody.Part
    ): Response<UploadResponse>
    
    @POST("api/mobile-login/")
    suspend fun login(
        @Body loginRequest: LoginRequest
    ): Response<LoginResponse>
}

// 上传录音示例
suspend fun uploadRecording(context: Context, filePath: String, originalFilename: String) {
    val file = File(filePath)
    val requestFile = file.asRequestBody("audio/wav".toMediaTypeOrNull())
    
    val username = "your_username".toRequestBody("text/plain".toMediaTypeOrNull())
    val password = "your_password".toRequestBody("text/plain".toMediaTypeOrNull())
    val filename = originalFilename.toRequestBody("text/plain".toMediaTypeOrNull())
    
    val filePart = MultipartBody.Part.createFormData(
        "recording", 
        file.name, 
        requestFile
    )
    
    try {
        val response = apiService.uploadRecording(username, password, filename, filePart)
        if (response.isSuccessful && response.body()?.success == true) {
            // 上传成功处理
        } else {
            // 错误处理
        }
    } catch (e: Exception) {
        // 异常处理
    }
}
```

### iOS (Swift + URLSession)

```swift
func uploadRecording(filePath: URL, filename: String, completion: @escaping (Result<Bool, Error>) -> Void) {
    let url = URL(string: "http://your-server-address:8000/api/mobile-upload/")!
    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    
    let boundary = UUID().uuidString
    request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
    
    var data = Data()
    
    // 添加用户名和密码
    data.append("--\(boundary)\r\n".data(using: .utf8)!)
    data.append("Content-Disposition: form-data; name=\"username\"\r\n\r\n".data(using: .utf8)!)
    data.append("your_username\r\n".data(using: .utf8)!)
    
    data.append("--\(boundary)\r\n".data(using: .utf8)!)
    data.append("Content-Disposition: form-data; name=\"password\"\r\n\r\n".data(using: .utf8)!)
    data.append("your_password\r\n".data(using: .utf8)!)
    
    // 添加文件名
    data.append("--\(boundary)\r\n".data(using: .utf8)!)
    data.append("Content-Disposition: form-data; name=\"filename\"\r\n\r\n".data(using: .utf8)!)
    data.append("\(filename)\r\n".data(using: .utf8)!)
    
    // 添加文件数据
    data.append("--\(boundary)\r\n".data(using: .utf8)!)
    data.append("Content-Disposition: form-data; name=\"recording\"; filename=\"\(filename)\"\r\n".data(using: .utf8)!)
    data.append("Content-Type: audio/wav\r\n\r\n".data(using: .utf8)!)
    
    do {
        let fileData = try Data(contentsOf: filePath)
        data.append(fileData)
        data.append("\r\n".data(using: .utf8)!)
    } catch {
        completion(.failure(error))
        return
    }
    
    data.append("--\(boundary)--\r\n".data(using: .utf8)!)
    
    let task = URLSession.shared.uploadTask(with: request, from: data) { data, response, error in
        if let error = error {
            completion(.failure(error))
            return
        }
        
        guard let data = data else {
            completion(.failure(NSError(domain: "No data", code: 0)))
            return
        }
        
        do {
            let json = try JSONSerialization.jsonObject(with: data) as? [String: Any]
            let success = json?["success"] as? Bool ?? false
            completion(.success(success))
        } catch {
            completion(.failure(error))
        }
    }
    
    task.resume()
}
```

## 错误处理

所有API返回统一的错误格式：

```json
{
    "success": false,
    "message": "错误描述信息"
}
```

### 常见错误代码

| 错误信息 | 描述 |
|---------|------|
| 用户名和密码不能为空 | 认证信息缺失 |
| 用户验证失败 | 密码错误 |
| 用户不存在 | 指定用户名不存在 |
| 没有上传文件 | 请求中缺少文件数据 |
| 必须提供文件名参数 | 缺少filename参数 |
| 不支持的文件格式 | 上传了不支持的音频格式 |

## 最佳实践

1. **错误重试机制**：实现网络请求失败的自动重试功能
2. **断点续传**：对于大文件，考虑实现断点续传功能
3. **文件压缩**：上传前对音频文件进行适当压缩，提高传输效率
4. **缓存管理**：合理管理本地缓存，避免重复上传相同文件
5. **网络状态监测**：在网络状态良好时进行上传操作

## 联系与支持

如有任何问题或需要技术支持，请联系开发团队：

- 邮箱：support@example.com
- 技术支持QQ群：123456789