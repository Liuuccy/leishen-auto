import requests
import psutil
import time
import os
import sys
import atexit
import signal

# ================== 配置常量 ==================
CONFIG_FILE = "config.ini"
CHECK_INTERVAL = 5          # 游戏监控轮询间隔（秒）
LEIGOD_CHECK_INTERVAL = 10  # 雷神未运行时的检查间隔（秒）
INACTIVITY_TIMEOUT = 3600   # 1小时无游戏运行则强制暂停
CONFIG_RELOAD_INTERVAL = 300  # 每5分钟强制检查配置更新

# 雷神主进程名（可后续扩展为配置项）
LEIGOD_PROCESSES = {"Leigod.exe", "leigod.exe","leigod_launcher.exe", "LeiGodAccelerator.exe"}

# 全局状态
global_token = None
global_games = []
_last_config_mtime = 0

# ================== 工具函数 ==================

def try_update_token():
    """安全调用 update_token，失败不影响主程序"""
    try:
        # 动态导入模块
        import update_token
        print("正在更新雷神 Token...")
        
        # 调用 main() 函数，注意它不应该退出程序
        success = update_token.main()
        
        if success:
            print("Token 更新成功")
            return True
        else:
            print("Token 更新失败（使用旧 Token）")
            return False
            
    except ImportError:
        print("未找到 update_token.py，跳过更新")
        return False
    except Exception as e:
        print(f"Token 更新异常: {e}")
        return False

def read_config(silent=False):
    """从 config.ini 读取 Token 和游戏列表"""
    if not os.path.exists(CONFIG_FILE):
        if not silent:
            example_content = """# === 雷神加速器自动暂停配置文件 ===
token = your_token_here

# 监控的游戏进程名（Windows 下为 .exe 文件名）
# 多个游戏用英文逗号分隔，支持前后空格
# 示例：Goose Goose Duck.exe, Stardew Valley.exe
games = Goose Goose Duck.exe
"""
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                f.write(example_content)
            print(f"未找到 {CONFIG_FILE}，已创建带注释的示例配置文件")
            print("请按说明编辑 config.ini 后重新运行程序")
            input("按回车键退出...")
        return None, []

    token = None
    games = []

    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith('#') or (line.startswith('[') and line.endswith(']')):
                    continue
                if '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip().lower()
                    value = value.strip()
                    if key == 'token':
                        token = value
                    elif key == 'games':
                        if value:
                            games = [g.strip() for g in value.split(',') if g.strip()]
                else:
                    if not silent:
                        print(f"第 {line_num} 行格式无效（应为 key = value）: {line}")
    except Exception as e:
        if not silent:
            print(f"读取配置文件失败: {e}")
        return None, []

    if not token:
        if not silent:
            print("Token 未设置！请编辑 config.ini 中的 token 字段")
            input("按回车键退出...")
        return None, []

    if not games:
        if not silent:
            print("未配置任何游戏！请检查 config.ini 中的 games 字段")
            input("按回车键退出...")
        return None, []

    return token, games

def reload_config_if_needed():
    """安全地重载配置文件（如果被修改）"""
    global global_token, global_games, _last_config_mtime
    try:
        if not os.path.exists(CONFIG_FILE):
            return
        mtime = os.path.getmtime(CONFIG_FILE)
        if mtime > _last_config_mtime:
            print("检测到 config.ini 已更新，正在重载配置...")
            new_token, new_games = read_config(silent=True)
            if new_token is not None and new_games:
                global_token = new_token
                global_games = new_games
                _last_config_mtime = mtime
                print(f"配置重载成功：监控 {len(new_games)} 个游戏")
            else:
                print("配置格式无效，跳过更新（继续使用旧配置）")
    except Exception as e:
        print(f"配置重载失败: {e}")

def is_leigod_running():
    """高效检查雷神是否在运行（忽略大小写）"""
    try:
        leigod_set_lower = {p.lower() for p in LEIGOD_PROCESSES}
        for proc in psutil.process_iter(['name']):
            name = proc.info['name']
            if name and name.lower() in leigod_set_lower:
                return True
        return False
    except (psutil.AccessDenied, psutil.NoSuchProcess):
        return False
    except Exception as e:
        print(f"检查雷神进程时出错: {e}")
        return False

def are_any_games_running(game_list):
    """检查是否有任一游戏在运行"""
    if not game_list:
        return False
    try:
        running_names = {proc.info['name'] for proc in psutil.process_iter(['name'])}
        return bool(set(game_list) & running_names)
    except Exception as e:
        print(f"获取进程列表失败: {e}")
        return False

def pause_leigod(token):
    """调用 API 暂停加速"""
    try:
        resp = requests.post(
            "https://webapi.leigod.com/api/user/pause",
            json={"account_token": token, "lang": "zh_CN"},
            headers={"Content-Type": "application/json"},
            timeout=3  # 缩短超时，避免主循环卡住
        )
        result = resp.json()
        code = result.get('code')
        msg = result.get('msg', '未知响应')

        if code == 0:
            print("加速已暂停")
            return True
        elif code == 400803:
            print("加速已处于暂停状态")
            return True
        elif code in (400004, 400005, 400006, 401, 403):
            print(f"Token 无效或已过期！错误码: {code}")
            return "INVALID"
        else:
            print(f"暂停失败 ({code}): {msg}")
            return False

    except requests.exceptions.Timeout:
        print("暂停请求超时（3秒）")
        return False
    except requests.exceptions.ConnectionError:
        print("网络连接失败，请检查网络")
        return False
    except Exception as e:
        print(f"暂停请求异常: {e}")
        return False

def on_exit():
    """程序退出时尝试暂停（仅当雷神仍在运行）"""
    global global_token
    if global_token and is_leigod_running():
        print("\n程序退出，检测到雷神运行中，尝试暂停加速...")
        pause_leigod(global_token)

def handle_shutdown():
    """处理系统关机信号"""
    print("\n系统关机检测，正在尝试暂停雷神加速...")
    on_exit()

# ================== 主逻辑 ==================

def main():
    global global_token, global_games, _last_config_mtime

    # 初始加载配置（不强制更新 Token）
    token, games = read_config()
    if token is None:
        return

    global_token = token
    global_games = games
    try:
        _last_config_mtime = os.path.getmtime(CONFIG_FILE)
    except:
        _last_config_mtime = 0

    print("雷神智能监控助手已启动")
    print(f"初始 Token 长度: {len(token)}")
    print(f"监控游戏 ({len(games)} 个): {games}")
    print("-" * 50)

    # ========== 初始化状态 ==========
    initial_leigod_state = is_leigod_running()
    if initial_leigod_state:
        print("检测到雷神已在运行")
        # 雷神已运行，立即尝试更新 Token
        try_update_token()
        # 重新加载配置（可能 Token 已更新）
        new_token, new_games = read_config(silent=True)
        if new_token and new_games:
            global_token = new_token
            global_games = new_games
            print("使用新 Token 和配置")
    else:
        print("雷神当前未运行")

    last_config_check_time = time.time()
    last_game_active_time = time.time()
    game_was_running = False
    leigod_was_running = initial_leigod_state  # 使用实际初始状态

    print(f"监控开始 - 雷神状态: {'运行中' if leigod_was_running else '已停止'}")

    while True:
        current_time = time.time()

        # 定期重载配置
        if current_time - last_config_check_time >= CONFIG_RELOAD_INTERVAL:
            reload_config_if_needed()
            last_config_check_time = current_time

        # 检查雷神当前是否运行
        leigod_running = is_leigod_running()

        # ========== 雷神启动事件 ==========
        # ========== 雷神状态变化检测 ==========
        if leigod_running and not leigod_was_running:
            # 当前运行 && 之前停止 = 雷神启动事件
            print("雷神已启动")
            # 每次雷神启动时，尝试更新 Token！
            if try_update_token():
                # 重新加载配置（因为 update_token 可能改了 config.ini）
                new_token, new_games = read_config(silent=True)
                if new_token and new_games:
                    global_token = new_token
                    global_games = new_games
                    print("使用新 Token 和配置")
                else:
                    print("配置无效，继续使用旧配置")
                    
        elif not leigod_running and leigod_was_running:
            # 当前停止 && 之前运行 = 雷神退出事件  
            print("雷神已退出") # 这个监控一直有问题，下午太困了，等下次吧
            if game_was_running:
                print("所有监控游戏已停止（因雷神退出）")
                print("正在暂停加速...")
                pause_leigod(global_token)
                game_was_running = False

        # ========== 更新状态供下次循环使用 ==========
        leigod_was_running = leigod_running  # 保存当前状态为下次的"之前状态"

        # 如果雷神没运行，休眠长一点
        if not leigod_running:
            time.sleep(LEIGOD_CHECK_INTERVAL)
            continue

        # ========== 游戏监控逻辑 ==========
        any_game_running = are_any_games_running(global_games)

        if any_game_running:
            if not game_was_running:
                print("检测到游戏启动，加速保持开启")
            game_was_running = True
            last_game_active_time = current_time  # 重置无游戏计时器
        else:
            # ========== 游戏退出逻辑 ==========
            if game_was_running:
                print("所有监控游戏已退出，正在暂停加速...")
                result = pause_leigod(global_token)
                if result == "INVALID":
                    print("Token 无效，请更新 config.ini 并重启脚本")
                    time.sleep(10)
                game_was_running = False

            # ========== 长时间无游戏运行逻辑 ==========
            if current_time - last_game_active_time >= INACTIVITY_TIMEOUT:
                print("超时保底：1小时内无游戏运行，强制暂停加速")
                pause_leigod(global_token)
                last_game_active_time = current_time

        time.sleep(CHECK_INTERVAL)

# ================== 启动入口 ==================

if __name__ == "__main__":
    # 注册退出处理
    atexit.register(on_exit)
    
    # 注册信号处理（Windows 下主要处理 Ctrl+C）
    def signal_handler(signum, frame):
        print(f"\n收到信号 {signum}，程序准备退出...")
        on_exit()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)  # Ctrl+C
    signal.signal(signal.SIGTERM, signal_handler)  # 终止信号
    
    try:
        main()
    except KeyboardInterrupt:
        print("\n用户中断，程序安全退出")
    except Exception as e:
        print(f"\n未预期错误: {type(e).__name__}: {e}")
        sys.exit(1)