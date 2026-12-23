# 阿里云 ECS 源码部署

## FastAPI 版本和语音

在服务器项目目录创建虚拟环境后运行 `python -m pip install -r requirements.txt`。
启动命令为 `python -m uvicorn backend.server:app --host 127.0.0.1 --port 8000 --workers 1`。
使用 systemd 时，将 ExecStart 指向项目内 .venv/bin/python，并使用上述模块参数。

多音标可填写 `/ænd; ɛnd/` 或 `/ænd/ /ɛnd/`。练习页会提供独立播放按钮。
服务器需要安装 espeak-ng，音标通过英语音素映射生成 WAV。部分扩展 IPA 符号暂不支持。
可用 `command -v espeak-ng` 和 `espeak-ng -v en-gb -w /tmp/test.wav "hello"` 检查引擎。
Ubuntu 可通过 `sudo apt install espeak-ng` 安装。其他系统先检查软件源是否提供该包。
更新代码或安装引擎后重启服务，使用 `sudo journalctl -u englishdata -n 100 --no-pager` 查看错误。

以下以 Ubuntu、应用目录 /opt/englishData 为例。使用 Python 虚拟环境安装 FastAPI 和 Uvicorn。服务默认监听 127.0.0.1:8000，适合通过 SSH 隧道或反向代理访问。

## 1. 上传源码和数据

先停止本地服务。在本地项目根目录打包，保留 SQLite 数据库和图片。不要复制虚拟环境。

```bash
tar --exclude='.venv' --exclude='.git' --exclude='__pycache__' --exclude='.DS_Store' -czf /tmp/englishData.tar.gz .
scp /tmp/englishData.tar.gz USER@ECS_IP:/tmp/
```

将 USER 和 ECS_IP 替换为 SSH 用户和实例公网 IP。服务器上执行

```bash
sudo apt update
sudo apt install -y python3 python3-venv espeak-ng
sudo mkdir -p /opt/englishData
sudo tar -xzf /tmp/englishData.tar.gz -C /opt/englishData
sudo useradd --system --no-create-home --shell /usr/sbin/nologin englishdata
sudo chown -R englishdata:englishdata /opt/englishData
sudo -u englishdata python3 -m venv /opt/englishData/.venv
sudo -u englishdata /opt/englishData/.venv/bin/python -m pip install -r /opt/englishData/requirements.txt
```

如果系统是 Alibaba Cloud Linux，请按该系统的软件包管理方式安装 Python 3、venv 支持和 espeak-ng。语音引擎用于服务器生成英语音频，缺失时页面会尝试浏览器语音。

## 2. 配置常驻服务

创建 /etc/englishdata.env，填写独立的强密码。避免把密码提交到源码仓库。使用 HTTPS 时添加 COOKIE_SECURE=1。

```ini
ADMIN_USERNAME=admin
ADMIN_PASSWORD=替换为随机长密码
```

```bash
sudo chmod 600 /etc/englishdata.env
```

创建 /etc/systemd/system/englishdata.service

```ini
[Unit]
Description=English Data Practice
After=network.target

[Service]
User=englishdata
Group=englishdata
WorkingDirectory=/opt/englishData
EnvironmentFile=/etc/englishdata.env
ExecStart=/opt/englishData/.venv/bin/python -m backend.server
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now englishdata
sudo systemctl status englishdata
curl -I http://127.0.0.1:8000/
```

查看日志可运行 `sudo journalctl -u englishdata -f`。

## 3. 访问

仅自己使用时，在本地执行

```bash
ssh -L 8000:127.0.0.1:8000 USER@ECS_IP
```

浏览器打开 http://localhost:8000 。安全组只需允许可信来源访问 SSH 端口，无需开放 8000。

需要公网访问时，在服务器前配置 Nginx 等反向代理，将请求转发至 http://127.0.0.1:8000，绑定域名并配置 HTTPS。安全组按需开放 80、443。启用 HTTPS 后在环境文件添加 COOKIE_SECURE=1 并重启服务。当前 FastAPI 应用没有登录限流，公网开放前应在代理层配置登录限流、请求大小限制和访问控制，并评估生产级服务方案。请勿直接暴露 8000 端口。

## 4. 更新与备份

更新前停止服务并备份 backend/data/words.sqlite3 和 frontend/uploads/。上传新代码时保留服务器现有数据库和图片目录，避免覆盖线上修改。更新后运行 `sudo systemctl restart englishdata` 并检查日志。迁移时若希望保留本地词库，请确保压缩包包含数据库；仅复制源码可能导致本地新增词句丢失。

FastAPI 接口文档位于 /docs。管理员会话保存在进程内，当前服务请保持单 worker。更新依赖时先运行虚拟环境中的 pip install -r requirements.txt，再重启服务。
