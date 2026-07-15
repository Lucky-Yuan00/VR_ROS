# YUBI（Yielding Universal Bidigital Interface，柔顺通用双手接口）

🌐 **项目主页：[yubi.airoa.io](https://yubi.airoa.io/)**

<p align="center">
  <img src="https://yubi.airoa.io/figs/yubi_gripper.png" alt="YUBI — 柔顺通用双手接口" width="640">
</p>

YUBI 是一个用于采集机器人操作数据的双手操作接口。本仓库是操作端的启动（bringup）工程：它启动编码器、手部相机、脚踏板或 Quest 控制器，并通过 ROS 2 连接数据采集后端。

## 相关项目

- **[yubi-app](https://github.com/airoa-org/yubi-app)** — 面向操作员的数据采集应用。
- **[yubi-core](https://github.com/airoa-org/yubi-core)** — 用于录制、上传和管理操作回合的 ROS 2 后端。
- **[rebake](https://github.com/airoa-org/rebake)** — 解码 ROS bag、查询数据，并转换为 LeRobot 训练数据。

## 快速配置指南

> 🚧 **正在建设中，敬请关注后续更新。**

## 依赖

- docker
- docker compose
- make

## 初始配置

### 夹爪配置（ESP32C6）

每个夹爪的开合角由运行 AS5601 编码器固件的 Seeed XIAO ESP32C6 读取；固件位于 [firmware/ESP32C6_AS5601/](firmware/ESP32C6_AS5601)。每块夹爪板只需烧录一次：

1. 安装 [Arduino IDE](https://www.arduino.cc/en/software/) 并添加 ESP32 开发板支持，选择 **XIAO_ESP32C6**（参见 [Seeed 入门指南](https://wiki.seeedstudio.com/ja/xiao_esp32c6_getting_started/)）。
2. 打开 [ESP32C6_AS5601.ino](firmware/ESP32C6_AS5601/ESP32C6_AS5601.ino)，设置 DEVICE_ID：左夹爪使用 L###，右夹爪使用 R###，例如 L003 或 R003。
3. 上传至开发板；每个夹爪重复操作。

### PC 配置（操作员计算机）

1. **克隆仓库（包含子模块）**

~~~bash
git clone https://github.com/airoa-org/yubi-sw.git --recursive
cd yubi-sw
~~~

2. **创建 udev 规则并标定编码器（宿主机）**

~~~bash
cd tools
sudo -E bash yubi_udev_setup.sh          # 便携式设备请添加 --variant portable
~~~

--variant 用于指定硬件配置，并决定 GUI 要查找的相机数量：

- stationary（默认）— yagura 固定架，两台手部相机（左/右）。
- portable — 手持式设备，三台相机（左/右及中间/头部相机）。

默认是 stationary；仅在便携式设备上添加 --variant portable。它与 .env 中的 ROBOT_VARIANT 对应。

运行时会打开 **Yubi Device Setup** 窗口，用于确认左右设备分配，并在写入规则前记录每个夹爪的闭合位置。GUI 会根据所选变体显示相机。

![Yubi Device Setup 窗口](docs/images/yubi-device-setup.png)

- 🟥 **Cameras** — 每个面板显示实时画面。移动左右夹爪并确认相应面板响应；若左右颠倒，点击 **Swap Cameras**。
- 🟩 **Encoders** — 每个面板显示实时开合值。开合夹爪并确认数值随之变化；若左右颠倒，点击 **Swap Encoders**。若无数值，重新插拔夹爪 USB 线后再次运行脚本。
- 🟦 **Capture MIN** — 将夹爪完全闭合，在对应侧点击 **Capture MIN**；左右两侧均需执行。
- 🟨 **APPLY** — 点击 **APPLY** 写入配置并退出；**Cancel** 不写入任何内容。

脚本会枚举两台 USB 相机（UVC）和基于 MCP2210 的编码器，记录开闭范围，并写入：

- /etc/yubi/encoder_limits.yaml（由 encoder_node 使用）
- /etc/udev/rules.d/99-yubi.rules（创建 /dev/yubi_* 符号链接）

随后重新插拔设备，或运行：

~~~bash
sudo udevadm trigger
~~~

> 若 docker.yubi.service 已安装并处于活动状态，脚本会在重写 udev 规则前停止它。若没有该 systemd 服务但 yubi 容器正运行，脚本会停止该容器，以防它占用 /dev/video*。脚本结束时不会重启 yubi；完成配置后请自行执行 docker compose up -d。

**可选：为 Quest 配置有线 DHCP**

若通过 USB Ethernet 而非 Wi‑Fi 连接 Meta Quest，请运行 tools/yubi_dhcp_setup.sh，使本机成为该网卡上的 DHCP 服务器，也可为 Quest 固定 IP：

~~~bash
# ip link  -> 记下 USB-Ethernet 适配器名称，例如 enxAABBCCDDEEFF
sudo ./tools/yubi_dhcp_setup.sh setup enxAABBCCDDEEFF \
    --quest-mac AA:BB:CC:DD:EE:FF --quest-ip 10.0.0.10
~~~

该脚本会配置静态 IP、DHCP 服务和网卡重插后的自动重启钩子。其他子命令：

- sudo ./tools/yubi_dhcp_setup.sh restart — 网卡重插后 udev 规则未触发时的手动恢复。
- sudo ./tools/yubi_dhcp_setup.sh status — 显示服务状态、UDP :67 监听器和近期租约。
- sudo ./tools/yubi_dhcp_setup.sh remove — 撤销全部配置，并恢复备份文件。

用 ./tools/yubi_dhcp_setup.sh --help 查看全部选项。

**可选：笔记本合盖时禁止休眠**

~~~bash
sudo ./tools/yubi_lid_setup.sh apply     # 忽略合盖（不休眠）
sudo ./tools/yubi_lid_setup.sh reset     # 恢复发行版默认值
./tools/yubi_lid_setup.sh status         # 显示当前合盖策略
~~~

apply 会写入 /etc/systemd/logind.conf.d/99-yubi-lid.conf，将合盖策略设为 ignore 并重启 systemd-logind；不会修改发行版主配置文件。reset 仅删除该 drop-in。

3. **配置环境变量**

~~~bash
cp .env.example .env
~~~

.env 控制 docker-compose，例如数据路径、MinIO 凭据和可选覆盖项；完整列表见 .env.example。

4. **选择机器人变体**

在 .env 中将 ROBOT_VARIANT 设为：

- stationary（默认）— yagura 机架、RealSense 头部相机、脚踏板。
- portable — 手持式机架、USB 中间相机、Quest 控制器按键。

5. **创建每台主机的配置覆盖项（PICO 地址、API key 等）**

每台主机的密钥和微调配置位于 yubi_bringup/config/local/<file>.yaml。该目录已被 gitignore，构建配置时会覆盖合并到 common/ 和 <variant>/ 之上。

~~~yaml
# yubi_bringup/config/local/robot_config.yaml
/**:
  ros__parameters:
    api_key: "your-real-api-key"
    base_url: "http://x.x.x.x:8000/api"
~~~

~~~yaml
# yubi_bringup/config/local/yubi_devices.yaml
pico_bridge_node:
  ros__parameters:
    pico_host: "127.0.0.1"
~~~

USB 连接 PICO 时，先执行 `adb forward tcp:65432 tcp:65432`；使用 Wi-Fi 时把 `pico_host` 改为 PICO 的 IP。每主机配置无需修改已提交的 common/*.yaml。

6. **构建 Docker 镜像**

~~~bash
make docker          # 构建 yubi-core 和 yubi，并生成 config/_runtime/
make docker-yubi-core      # 仅 yubi-core
make docker-yubi   # 仅 yubi
make build-config    # 从 common + <variant> [+ local] 重新生成运行时配置
~~~

make docker 会先运行 build-config。编辑 yubi_bringup/config/{common,stationary,portable,local}/ 中任意文件后，都应重新运行 make build-config。

也可使用 docker compose：

~~~bash
docker compose --profile build-only build yubi_core_builder
docker compose build yubi web_video_server
~~~

make docker 更简单，也是 CI 使用的方式。

### PICO 配置（PICO 头显）

本仓库通过 `airoa_pico_bridge` 接收已有 PICO Unity/OpenXR 应用提供的
`pico_yubi_pose_v1` TCP JSON 流。它采集头部和两个手柄的位姿与追踪状态；
不生成不存在的按键、摇杆或电量数据。

1. **建立 USB 端口转发（或改用 PICO Wi-Fi IP）**

~~~bash
adb forward tcp:65432 tcp:65432
~~~

2. **先检查真实数据流**

~~~bash
ros2 run airoa_pico_bridge pico_stream_check --host 127.0.0.1 --port 65432 --packets 10
~~~

成功时会打印十个递增的 `seq` 和左右手的 `valid/connected`，最后输出 `PASS`。

## 使用方法

1. **启动 PICO Unity/OpenXR 应用**

戴上 PICO 并启动发送 `pico_yubi_pose_v1` 的应用。它必须在启动采集栈前运行，以便 `pico_bridge_node` 连接并接收手柄与头部位姿。

2. **启动采集栈**

~~~bash
docker compose up -d
~~~

这会启动完整的数据采集栈。yubi 服务的容器命令为：

~~~bash
ros2 launch yubi_bringup yubi_data_collection.launch.py
~~~

因此 USB 相机、RealSense 管线、脚踏板/Quest 输入、编码器、rosbridge 和任务命令分发节点都会自动启动，无需手动运行。

config-init 会在 yubi_core 启动前一次性运行 build_runtime_configs.py，确保每次 up 时合并配置均为最新。

3. **确认 ROS 2 已接收到 PICO 数据**

~~~bash
docker exec yubi bash -lc 'source /root/ros_entrypoint.sh && ros2 topic echo --once /quest/controller/left/state'
docker exec yubi bash -lc 'source /root/ros_entrypoint.sh && ros2 topic echo --once /quest/controller/right/tracked'
docker exec yubi bash -lc 'source /root/ros_entrypoint.sh && ros2 run tf2_ros tf2_echo quest_origin left_hand_root'
~~~

前两条命令必须分别显示 `quest_id: pico` 和 `data: true`；最后一条在移动左手柄时应持续输出变化的 transform。首次只做小幅、缓慢的前/上/右移动，用来确认默认的 Unity→ROS 坐标转换方向；未确认前不要把这些位姿用于机器人控制。

## 端到端数据采集

1. **安装数据采集应用 yubi-app。** 按 [yubi-app 配置指南](https://github.com/airoa-org/yubi-app#setup) 启动后端、Web 前端及内置 MinIO。
2. **在 Web 应用中配置机器人和任务**（http://localhost:3000/web）：
   - 创建机器人并签发 API key。
   - 在 yubi_bringup/config/local/robot_config.yaml 中设置 api_key，并将 base_url 指向 yubi-app 后端（端口 8000）。
   - 创建任务并分配给机器人。
   - 详细步骤见 [yubi-app 用户指南](https://github.com/airoa-org/yubi-app/blob/main/docs/user-guide.md)。
3. **运行 bringup 并采集数据。** 启动 YUBI（docker compose up -d），然后操作设备，为指定任务录制回合。
4. **录制自动上传。** 回合结束后默认上传到本地 MinIO；如需外部/远程 S3，请配置 upload_targets.yaml，见 [yubi-core 上传参考](https://github.com/airoa-org/yubi-core/blob/main/docs/configuration.md#upload_targetsyaml)。
5. **下载并处理。** 从 MinIO 获取录制数据，再用 [rebake](https://github.com/airoa-org/rebake) 转换为训练数据。

使用 [MinIO client](https://min.io/docs/minio/linux/reference/minio-mc.html)：

~~~bash
mc alias set yubi http://localhost:9000 minioadmin minioadmin
mc cp --recursive yubi/data/ ./recordings/
~~~

或使用 AWS CLI：

~~~bash
aws --endpoint-url http://localhost:9000 s3 cp --recursive s3://data/ ./recordings/
# credentials: AWS_ACCESS_KEY_ID=minioadmin AWS_SECRET_ACCESS_KEY=minioadmin
~~~

## 服务

docker-compose.yml 会启动以下服务：

| 服务 | 容器名称 | 说明 |
|---------|----------------|-------------|
| minio | minio | 用于录制数据的 S3 兼容对象存储 |
| minio-init | minio-init | 一次性初始化容器，创建 data bucket |
| yubi | yubi | Yubi bringup：硬件驱动、相机、脚踏板、rosbridge、任务命令分发 |
| yubi_core | yubi_core | AIRoA 数据采集：任务接收、录制管理、录制门控、上传和任务序列管理 |
| yubi_core_builder | _(仅构建)_ | yubi_core Dockerfile 的镜像构建目标；运行时不会启动。 |
| web_video_server | web_video_server | 相机画面的 HTTP 视频流服务器 |
| lock_server | lock_server | 广播可用机器人 UUID；在 127.0.0.1:28080 提供 GET /v1/robot，供 yubi-app 前端选择机器人 |

> docker compose 子命令使用**服务**名，例如 docker compose logs yubi_core；原始 docker 命令使用**容器**名，例如 docker exec -it yubi_core bash。

## 变体

**变体（variant）**描述一套硬件配置，例如 yagura 或手持式设备。激活变体由 .env 中的 ROBOT_VARIANT 选择，也可在单次调用中通过 ros2 launch ... robot_variant:=portable 指定。

### 当前变体

| 变体 | 中间相机 | 任务输入 | robot_type |
|---|---|---|---|
| stationary | RealSense（/camera/camera/*） | 脚踏板 | "yubi" |
| portable | USB 相机（/center_camera/*） | Quest 控制器按键 + 夹爪状态 | "yubi_portable" |

两种变体都会运行编码器节点、两台手部 USB 相机和 Quest bridge。

### 配置布局

~~~text
yubi_bringup/config/
├── common/                       # 所有变体共享
│   ├── yubi_devices.yaml         # 手部相机、quest_bridge、编码器
│   ├── robot_config.yaml         # 后端 / S3 / 元数据 / 通用 record_topics
│   ├── recording_gate.yaml       # 通用 health / TF / vr_tracking / duration
│   └── upload_targets.yaml
├── stationary/                   # 覆盖 common/
├── portable/                     # 覆盖 common/
├── local/                        # 已 gitignore 的每主机覆盖（第 3 层）
└── _runtime/<variant>/           # 已 gitignore，由 build_runtime_configs.py 生成
~~~

### 合并机制

有两类由 ROBOT_VARIANT 驱动的并行层：

- **yubi_devices.yaml**：ROS 2 launch 将其作为多参数 YAML 栈加载，parameters=[common, variant, local]。launch 文件按存在性驱动：仅当节点 YAML key 出现在合并集合中才会启动。要添加硬件，在 common 或变体中添加配置段，并在 yubi_bringup/yubi_bringup/launch_registry.py 添加条目。
- **robot_config.yaml / recording_gate.yaml / upload_targets.yaml**：由 yubi_bringup/tools/build_runtime_configs.py 预合并至 config/_runtime/<variant>/，随后挂载到数据采集容器。编辑后运行 make build-config。

合并语义：字典递归合并；覆盖层的列表替换基础列表；可在覆盖层使用 key: {__extend__: [...]} 追加列表项。

### 命令行覆盖变体

~~~bash
ros2 launch yubi_bringup yubi_data_collection.launch.py robot_variant:=portable
~~~

该命令仅对单次 launch 绕过 .env。挂载的运行时 YAML 仍遵循 compose 中的 ROBOT_VARIANT；若要让容器使用便携式配置：

~~~bash
ROBOT_VARIANT=portable docker compose up -d --force-recreate config-init
~~~

## 手动使用

进入 yubi 容器：

~~~bash
docker compose exec yubi bash
~~~

### 启动完整 bringup（容器内）

~~~bash
ros2 launch yubi_bringup yubi_data_collection.launch.py
~~~

该 launch 文件会启动 USB 相机、RealSense 管线、脚踏板节点、rosbridge websocket 和任务命令分发节点。

### 重建工作空间（容器内）

~~~bash
colcon build --symlink-install
source install/setup.bash
~~~

修改 Python 包后都要重新运行 colcon build；URDF/Xacro 修改无需重建。

## 故障排除

1. **夹爪手指无法移动** — 重新插拔该夹爪 USB 线。若仍无效，重新运行 udev 配置：cd tools && sudo -E bash yubi_udev_setup.sh。
2. **夹爪位姿未被追踪** — 检查头显中的 **YubiQuestApp** 是否正在运行。
3. **相机无法工作** — 重新插拔相机 USB 线；若仍无效，重新运行 udev 配置。

## 开发

~~~bash
make help          # 显示可用目标
make lint          # 运行 ruff 检查器及格式检查
make test          # 使用 pytest 运行单元测试
make test-config   # 仅运行 build_runtime_configs / 变体测试
make build-config  # 从 common + variant [+ local] 重新生成运行时配置
make docker        # 构建全部 Docker 镜像（yubi + yubi-core）
~~~

## 贡献者

- Khrapchenkov Petr
- Takuya Okubo
- Naoaki Kanazawa
- Miki Ma
- Naruya Kondo
- Jumpei Arima
- Yuki Noguchi

## 参与贡献

欢迎贡献！开发环境配置与指南请看 [CONTRIBUTING.md](CONTRIBUTING.md)，行为规范见 [Code of Conduct](CODE_OF_CONDUCT.md)。

## 引用

若在研究中使用 YUBI，请引用：

~~~bibtex
@misc{ohkawa2026yubi,
      title={{YUBI}: Yielding Universal Bidigital Interface for Bimanual Dexterous Manipulation at Scale},
      author={Takehiko Ohkawa and Jumpei Arima and Yuki Noguchi and Masatoshi Tateno and Makoto Sugiura and Takuya Okubo and Kengo Ikeuchi and Yuma Shin and Hiroki Nishizawa and Naoaki Kanazawa and Yuki Wakayama and Daiki Fukunaga and Koshi Makihara and Tomohiro Motoda and Floris Erich and Yukiyasu Domae and Tatsuya Matsushima and Yohishiro Okumatsu and Kei Ota},
      year={2026},
      eprint={2606.10244},
      archivePrefix={arXiv},
      primaryClass={cs.RO},
      url={https://arxiv.org/abs/2606.10244},
}
~~~

## 许可证

本项目采用 [Apache License 2.0](LICENSE) 许可证。
