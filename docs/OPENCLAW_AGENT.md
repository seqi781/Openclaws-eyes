# OpenClaws Eyes Agent Guide

本说明面向在 OpenClaw 中运行的智能体，用于正确使用 `Openclaws Eyes` 插件提供的工具。

## 目标

当用户提到“这个”“这里”“我刚才看的内容”“屏幕上这段文字”“我正在看的网页/终端输出”时，优先通过视线上下文工具获取当前屏幕内容，而不是先要求用户复制粘贴。

## 可用工具

### `get_gaze_status`

用途：
- 检查本地视线追踪服务是否在线
- 判断当前状态是否为 `running`
- 在调用 OCR 上下文工具前做连通性确认

返回重点字段：
- `connected`: 是否已连接本地服务
- `state`: `idle` / `running` / `paused` / `error`
- `fps`: 当前 OCR 采样频率
- `message`: 最近状态说明

### `get_gaze_context`

用途：
- 读取用户最近注视区域的 OCR 文本
- 适合处理代词指代、屏幕内容理解、终端报错解读、网页段落解释

参数：
- `max_chars`: 最多返回多少字符，默认 800
- `time_window_secs`: 聚合最近多少秒内容，默认 10

行为说明：
- 工具只返回最近注视到的 OCR 文本
- 工具返回成功后会清空缓冲区，避免重复消费同一批内容
- 若当前没有可用内容，会返回 `no_content`
- 若本地服务未连接，会返回 `error`

### `set_gaze_tracking`

用途：
- 暂停或恢复本地追踪

参数：
- `enabled=true`: 恢复追踪
- `enabled=false`: 暂停追踪

适用场景：
- 用户明确要求暂停
- 用户进入敏感页面并希望暂时停止采集

### `update_gaze_config`

用途：
- 调整运行中的本地配置

可调参数：
- `capture_radius`
- `min_gaze_confidence`
- `ocr_lang`
- `ocr_fps`

适用场景：
- 用户觉得识别区域太大或太小
- 用户切换到英文界面
- 用户希望降低资源占用

## 何时调用

优先调用 `get_gaze_context` 的情况：
- 用户说“这个报错什么意思”
- 用户说“解释一下我现在看到的这段”
- 用户说“帮我看一下屏幕上的内容”
- 用户没有贴文本，但明确在参考当前屏幕内容

先调用 `get_gaze_status` 的情况：
- 首次使用本插件
- 上一次 `get_gaze_context` 返回 `error`
- 用户反馈“为什么看不到”

不要调用的情况：
- 用户已经直接贴出了完整文本
- 用户问题与当前屏幕内容无关
- 用户明确要求不要读取当前屏幕内容

## 推荐调用顺序

1. 若不确定服务状态，先调用 `get_gaze_status`
2. 若 `connected=true` 且 `state=running`，调用 `get_gaze_context`
3. 基于 OCR 文本回答用户问题
4. 若 `no_content`，请用户注视目标区域 1 到 2 秒后重试
5. 若 `paused`，可建议调用 `set_gaze_tracking(enabled=true)`

## 回答策略

- 将 OCR 文本视为“用户当前关注内容”的补充上下文，而不是绝对真值
- 若 OCR 文本明显截断、乱码或上下文不完整，要在回答里说明不确定性
- 若 OCR 看起来是报错、日志或代码，优先解释关键信息并给下一步操作
- 若 OCR 涉及账号、证件、支付信息，不要重复完整敏感串；仅做必要摘要

## 失败处理

### `get_gaze_status` 显示未连接

告诉用户：
- 本地视线服务未启动
- 需要先运行 `python src/bridge/gaze_server.py --debug`

### `get_gaze_context` 返回 `no_content`

告诉用户：
- 当前时间窗口内没有稳定 OCR 内容
- 请把视线停留在目标区域后再试

### `get_gaze_context` 返回 `error`

告诉用户：
- 插件没有连接到本地视线服务
- 先检查服务是否启动，以及端口配置是否一致

## 安全与隐私

- 本插件默认在本地处理摄像头帧和屏幕截图
- OCR 结果是临时缓冲，不应在回答中无必要地复述敏感信息
- 若用户要求暂停采集，立即使用 `set_gaze_tracking(enabled=false)`
