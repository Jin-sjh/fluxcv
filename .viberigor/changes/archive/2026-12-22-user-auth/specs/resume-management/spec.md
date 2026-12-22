# Spec Delta

## MODIFIED Requirements

### Requirement: 操作状态与错误处理
管理页任一写操作进行中 SHALL 禁用「新建简历」、全部行操作按钮与对应对话框确认按钮，并显示处理中文案（创建中、保存中、投递中、淘汰中、复制中、删除中），MUST NOT 重复提交。操作成功 SHALL 显示状态提示并刷新列表；操作失败 SHALL 显示错误提示且不改变列表。列表与全部写操作需要有效登录会话：没有会话或会话失效收到 401 时 SHALL 清除本地会话并跳转登录页，登录成功后回到 `/resumes`；服务端未配置会话密钥收到 503 `AUTH_NOT_CONFIGURED` 时 SHALL 显示错误与「重试」，MUST NOT 跳转登录。

#### Scenario: 操作进行中禁用按钮
- **WHEN** 某个写操作请求尚未返回
- **THEN** 对应按钮处于禁用状态并显示处理中文案，再次点击不发送请求

#### Scenario: 会话失效时跳转登录
- **WHEN** 会话过期或被登出后打开 `/resumes`，列表请求收到 401
- **THEN** 清除本地会话并跳转登录页；登录成功后回到 `/resumes` 并能加载列表

#### Scenario: 服务端未配置会话密钥时提示并重试
- **WHEN** 服务端 `FLUXCV_JWT_SECRET` 未配置，打开 `/resumes` 收到 503 `AUTH_NOT_CONFIGURED`
- **THEN** 显示错误提示与「重试」按钮，不跳转登录页；配置并重启服务端后点击「重试」能加载列表
