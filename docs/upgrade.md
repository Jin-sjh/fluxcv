# fluxCV 升级指南（单机 Docker Compose）

> 适用场景：`postgres` + `backend` + `caddy` 单机部署，域名 DNS 已指向该主机，防火墙已放行 80/443。

---

## 1. 数据存储位置速查

| 数据 | 存储位置 | 升级策略 |
|---|---|---|
| 账号、档案、点库、简历快照、积分钱包、用量、治理事件 | PostgreSQL 命名卷 `postgres-data` | **不动卷即保留** |
| 上传的 Logo、演示 seed JSON | 命名卷 `backend-data`（通常为 `fluxcv_backend-data`） | **不动卷即保留** |
| 域名、数据库密码 | 仓库根目录 `.env` | git 忽略，**升级不覆盖** |
| JWT 密钥、管理令牌、LLM API Key | `deploy/config/.env` | git 忽略，**升级不覆盖** |
| 数据库表结构版本 | `schema_migrations` 表（当前版本 3） | 启动时自动幂等迁移 |

---

## 2. 标准升级流程

> **⚠️ 先备份，再操作。每一步建议先在测试环境演练。**

### 2.1 升级前备份（必做）

```bash
cd /path/to/fluxcv

# 1) 数据库备份（自动走 compose 内 postgres 容器，无需宿主机装 pg_dump）
./tools/backup-db.sh

# 2) 文件卷备份（卷名先用 docker volume ls 确认）
mkdir -p backups
docker run --rm \
  -v fluxcv_backend-data:/data:ro \
  -v "$PWD/backups:/backups" \
  -v "$PWD/tools:/tools:ro" \
  ubuntu:24.04 bash /tools/backup-data.sh /data /backups

# 3) 配置文件备份（含密钥，注意权限）
chmod 700 backups
cp .env backups/env.$(date +%Y%m%d)
cp deploy/config/.env backups/backend-env.$(date +%Y%m%d)
chmod 600 backups/env.* backups/backend-env.*

# 4) 校验备份完整
cd backups && sha256sum -c fluxcv-db-*.dump.sha256 && cd ..
```

> 备份产物：`fluxcv-db-<UTC>.dump` + `.sha256`，`fluxcv-data-<UTC>.tar.gz` + `.sha256`。  
> 归档未加密，**请限制 `backups/` 目录访问权限**，并定期拷贝到服务器之外。

---

### 2.2 给当前镜像打标签（留回退点）

Compose 重建会覆盖 `fluxcv-backend:latest`、`fluxcv-caddy:latest`，先保存旧镜像：

```bash
docker tag fluxcv-backend:latest fluxcv-backend:pre-upgrade-$(date +%Y%m%d)
docker tag fluxcv-caddy:latest   fluxcv-caddy:pre-upgrade-$(date +%Y%m%d)
docker images | grep fluxcv
```

---

### 2.3 更新代码

```bash
git fetch origin
git status                 # 确认服务器上无未提交改动
git pull --ff-only         # 或切换到发布 tag：git checkout vX.Y.Z
```

确认两个配置文件仍在且权限正常：

```bash
ls -la .env deploy/config/.env
# deploy/config 目录需对 UID 10001 可写（模型配置接口会原子写回）
```

---

### 2.4 先构建，再切换（缩短不可用时间）

```bash
docker compose build          # 旧服务继续运行，先构建新镜像
docker compose up -d          # 只重建有变化的 backend / caddy；postgres 不重建
```

**启动顺序**：
1. `postgres` 已在运行，健康检查通过
2. `backend` 启动 → lifespan 依次执行：
   - `ensure_schema()`：advisory lock 下按版本顺序执行未应用迁移（**幂等**，不清空数据）
   - `FLUXCV_SEED_DEMO_DATA=true` 时：从 `DATA_DIR` 幂等导入演示数据（`ON CONFLICT DO NOTHING`）
   - `ensure_demo_account()`：演示账号同步
3. `caddy` 等待 `backend` 健康后启动

---

### 2.5 验证

```bash
docker compose ps
docker compose logs --tail=100 backend
curl -fsS https://你的域名/api/health
curl -I https://你的域名/ | grep -i "strict-transport-security\|content-security-policy"
```

**人工验证清单**：
- [ ] 已有账号能登录
- [ ] 「我的简历」列表数据正常
- [ ] 点库项目/经历点完整
- [ ] 积分余额正确（演示账号显示「免扣」）
- [ ] 模型配置弹窗能打开、连接测试正常
- [ ] 运维面 `/admin/accounts` 可访问（需管理令牌）

---

## 3. 回退方案

### 情况 A：代码有问题，**数据库未发生不兼容迁移**（或迁移向后兼容）

```bash
# 恢复旧镜像标签
docker tag fluxcv-backend:pre-upgrade-YYYYMMDD fluxcv-backend:latest
docker tag fluxcv-caddy:pre-upgrade-YYYYMMDD   fluxcv-caddy:latest
docker compose up -d --no-build
```

或者：
```bash
git checkout <旧版本提交或tag>
docker compose up -d --build
```

---

### 情况 B：新版本已执行数据库迁移，**旧代码不兼容新库结构**

迁移只有 up、没有 down，**只能恢复升级前的数据库备份**：

```bash
docker compose stop backend

# 1) 校验归档
cd backups && sha256sum -c fluxcv-db-<UTC>.dump.sha256 && cd ..

# 2) 拷 dump 进 postgres 容器
docker compose cp backups/fluxcv-db-<UTC>.dump postgres:/tmp/fluxcv-db-<UTC>.dump

# 3) 重建空库（会清空现有库，先确认已备份！）
docker compose exec -T postgres sh -c \
  'dropdb -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'

# 4) 恢复（单事务，失败自动回滚）
docker compose exec -T postgres pg_restore \
  --no-owner --no-privileges --exit-on-error --single-transaction \
  -U fluxcv -d fluxcv /tmp/fluxcv-db-<UTC>.dump

# 5) 清理容器内临时文件
docker compose exec -T postgres rm -f /tmp/fluxcv-db-<UTC>.dump

# 6) 启动 backend（lifespan 幂等迁移兜底）
docker compose start backend
```

> **注意**：恢复备份会回到升级前那个时间点，**升级后到恢复之间产生的数据会丢失**。所以**升级前备份 + 低峰期操作**很重要。

---

## 4. 常见坑与避雷指南

| 坑 | 后果 | 正确做法 |
|---|---|---|
| `docker compose down -v` | 删除 `postgres-data`、`backend-data` 卷，**全量数据丢失** | 只用 `restart`、`up -d`、`down`（不带 `-v`） |
| 修改已初始化的 `POSTGRES_PASSWORD` | backend 连不上数据库 | 如需改密码：先进库 `ALTER USER`，再同步 `.env` |
| 升级高峰期操作 | 用户感知中断、LLM 调用失败 | 选低峰期，提前公告，做好回退预案 |
| 迁移写成破坏性变更（删列、改类型） | 回退旧代码跑不起来 | 迁移只做**加表/加列/加索引**，不删改旧列 |
| 把 `.env` 或 `deploy/config/.env` 误提交 | 密钥泄露、覆盖生产配置 | 确认 `.gitignore` 包含这两文件，升级前后 `git status` 核对 |
| 备份目录权限过大 | 账号哈希、用户数据泄露 | `chmod 700 backups && chmod 600 backups/*` |

---

## 5. 升级前检查清单（建议打印贴在工位）

```
[ ] 已阅读变更日志 / 发布说明，确认是否含数据库迁移
[ ] 已在测试环境完整跑通升级 + 回退演练
[ ] 已执行 backup-db.sh + backup-data.sh + 校验 sha256
[ ] 已给当前镜像打 pre-upgrade 标签
[ ] 确认 .env / deploy/config/.env 存在且权限正确
[ ] 已通知用户维护窗口（建议 30 分钟）
[ ] 升级后验证清单逐项勾选
[ ] 回退方案已确认、可在 10 分钟内执行完毕
```

---

## 6. 进阶：自动化升级脚本（可选）

项目根目录可放 `tools/upgrade.sh`，内容参考：

```bash
#!/usr/bin/env bash
# fluxCV 自动化升级脚本（交互式）
# 用法：./tools/upgrade.sh [--no-backup] [--tag vX.Y.Z]

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

# 1. 参数解析
BACKUP=true
TARGET_TAG=""
while [[ $# -gt 0 ]]; do
  case $1 in
    --no-backup) BACKUP=false; shift ;;
    --tag) TARGET_TAG="$2"; shift 2 ;;
    *) echo "未知参数: $1"; exit 1 ;;
  esac
done

# 2. 备份
if [ "$BACKUP" = true ]; then
  echo "=== 执行升级前备份 ==="
  ./tools/backup-db.sh
  mkdir -p backups
  docker run --rm \
    -v fluxcv_backend-data:/data:ro \
    -v "$PWD/backups:/backups" \
    -v "$PWD/tools:/tools:ro" \
    ubuntu:24.04 bash /tools/backup-data.sh /data /backups
  chmod 700 backups
  cp .env backups/env.$(date +%Y%m%d)
  cp deploy/config/.env backups/backend-env.$(date +%Y%m%d)
  chmod 600 backups/env.* backups/backend-env.*
  cd backups && sha256sum -c fluxcv-db-*.dump.sha256 && cd ..
  echo "备份完成并校验通过"
fi

# 3. 打标签
echo "=== 保存当前镜像 ==="
docker tag fluxcv-backend:latest fluxcv-backend:pre-upgrade-$(date +%Y%m%d)
docker tag fluxcv-caddy:latest   fluxcv-caddy:pre-upgrade-$(date +%Y%m%d)

# 4. 更新代码
echo "=== 更新代码 ==="
git fetch origin
if [ -n "$TARGET_TAG" ]; then
  git checkout "$TARGET_TAG"
else
  git pull --ff-only
fi

# 5. 构建并切换
echo "=== 构建新镜像 ==="
docker compose build
echo "=== 切换服务（短暂不可用） ==="
docker compose up -d

# 6. 健康检查
echo "=== 等待服务就绪 ==="
sleep 5
for i in {1..12}; do
  if curl -fsS https://${DOMAIN:-localhost}/api/health >/dev/null 2>&1; then
    echo "✓ 健康检查通过"
    exit 0
  fi
  echo "等待中... ($i/12)"
  sleep 5
done

echo "✗ 健康检查失败，请人工介入"
echo "回退命令："
echo "  docker tag fluxcv-backend:pre-upgrade-$(date +%Y%m%d) fluxcv-backend:latest"
echo "  docker tag fluxcv-caddy:pre-upgrade-$(date +%Y%m%d) fluxcv-caddy:latest"
echo "  docker compose up -d --no-build"
exit 1
```

使用前先 `chmod +x tools/upgrade.sh`。

---

## 7. 相关文档

- [生产部署详细步骤](../README.md#生产部署单机-docker-compose--caddy)
- [备份与恢复脚本说明](../README.md#备份与恢复)
- [数据库迁移机制](../backend/app/db/migrations.py)
- [CI/CD 流程](../.github/workflows/ci.yml)