# Spec Delta

## MODIFIED Requirements

### Requirement: 前端后端地址统一
前端 SHALL 通过 `NEXT_PUBLIC_API_URL` 读取后端基地址：变量未定义时使用 `http://localhost:8000`；变量显式定义为空字符串时使用空基地址，使所有请求以同源相对路径发往当前站点（如 `/api/...`、`/uploads/...`、`/api/health`）；变量为非空值时使用该地址（忽略末尾多余的 `/`）。前端 MUST NOT 读取 `NEXT_PUBLIC_API_BASE_URL`。连接测试、导出下载、上传与运维面请求 SHALL 通过 api-client 与同一地址发出。

#### Scenario: 连接测试与其他请求同一地址
- **WHEN** 用户在简历页点击连接测试
- **THEN** 请求发往 `NEXT_PUBLIC_API_URL` 指定的地址（显式空值时发往同源相对路径），并附带令牌

#### Scenario: 旧变量不再生效
- **WHEN** 只设置了 `NEXT_PUBLIC_API_BASE_URL`
- **THEN** 请求仍发往默认地址，旧变量被忽略

#### Scenario: 未设置变量保持本地默认
- **WHEN** 构建或运行时未定义 `NEXT_PUBLIC_API_URL`
- **THEN** 请求发往 `http://localhost:8000`，本地前端开发保持可用

#### Scenario: 显式空值使用同源相对路径
- **WHEN** 以显式空字符串 `NEXT_PUBLIC_API_URL=""` 构建前端
- **THEN** 静态产物中的请求基地址为空，登录、注册、业务请求、导出下载、Logo 上传与管理配置均请求当前站点的 `/api/...` 等同源路径
