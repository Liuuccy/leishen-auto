import os
import re
import glob
from datetime import datetime
import sys

# 日志目录
# LOG_DIR = os.path.join(os.path.dirname(__file__), 'resources', 'llogs')
# CONFIG_PATH = os.path.join(os.path.dirname(__file__), 'config.ini')
# print("根路径1",LOG_DIR,os.path.dirname(__file__))
BASE_DIR = os.getcwd()  # 获取当前工作目录
LOG_DIR = os.path.join(BASE_DIR, 'resources', 'llogs')
CONFIG_PATH = os.path.join(BASE_DIR, 'config.ini')
# print("根路径1", LOG_DIR, "当前工作目录:", BASE_DIR)
def find_latest_log():
    """查找 resources/llogs/main-*.log 中符合日期格式的最新文件（支持 YYYY-M-D 或 DD-MM-YYYY）"""
    pattern = os.path.join(LOG_DIR, "main-*.log")
    log_files = glob.glob(pattern)
    
    if not log_files:
        print("未找到任何 main-*.log 日志文件")
        return None

    def parse_date(filename):
        base = os.path.basename(filename)
        # 尝试提取日期部分：main-后面、.log前面
        if base.startswith("main-") and base.endswith(".log"):
            date_str = base[5:-4]  # 去掉 "main-" 和 ".log"
            parts = date_str.split("-")
            if len(parts) == 3 and all(p.isdigit() for p in parts):
                # 判断是 YYYY-M-D 还是 DD-MM-YYYY
                try:
                    # 尝试 YYYY-M-D（你的实际格式）
                    year, month, day = map(int, parts)
                    if 2000 <= year <= 2030 and 1 <= month <= 12 and 1 <= day <= 31:
                        return datetime(year, month, day)
                except ValueError:
                    pass
                
                try:
                    # 尝试 DD-MM-YYYY（旧格式）
                    day, month, year = map(int, parts)
                    if 1 <= day <= 31 and 1 <= month <= 12 and 2000 <= year <= 2030:
                        return datetime(year, month, day)
                except ValueError:
                    pass
        
        return datetime.min  # 无效日期放最后

    valid_logs = [f for f in log_files if parse_date(f) != datetime.min]
    if not valid_logs:
        print("未找到符合日期格式的日志文件")
        return None

    latest = max(valid_logs, key=parse_date)
    print(f"使用最新日志: {os.path.basename(latest)}")
    return latest

def extract_token_from_file(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
    except Exception as e:
        print(f"读取日志失败: {e}")
        return None

    # 优先精确匹配 JSON 中的 account_token（不限长度和字符）
    account_tokens = re.findall(r'"account_token"\s*:\s*"([^"]+)"', content)
    
    if account_tokens:
        latest_token = account_tokens[-1]  # 最后一个
        print(f"✅ 从 JSON 提取到 account_token ({len(latest_token)} 位): {latest_token[:10]}...{latest_token[-6:]}")
        return latest_token

    # 备用：尝试其他格式（谨慎使用）
    print("⚠️ 未找到 JSON 格式的 account_token")
    return None

def update_config_ini(token):
    """更新 config.ini，保留 games 配置（如果已有）"""
    import configparser

    config = configparser.ConfigParser(comment_prefixes=('#', ';'), allow_no_value=True)
    config.optionxform = str  # 保持大小写

    # 尝试读取现有 config.ini（兼容无 section 的旧格式）
    games_list = 'Goose Goose Duck.exe, Stardew Valley.exe'  # 默认值
    if os.path.exists(CONFIG_PATH):
        try:
            # 先尝试标准方式读取
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                config.read_file(f)
        except:
            # 如果失败，手动解析 games（兼容旧格式）
            try:
                with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                for line in lines:
                    line = line.strip()
                    if line.startswith('games') and '=' in line:
                        games_list = line.split('=', 1)[1].strip()
                        break
            except Exception as e:
                print(f"解析旧 config.ini games 字段失败: {e}")

    # 确保有 DEFAULT section
    if 'DEFAULT' not in config:
        config['DEFAULT'] = {}

    config['DEFAULT']['token'] = token
    config['DEFAULT']['games'] = games_list

    # 写回 config.ini
    try:
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            f.write("# === 雷神加速器自动暂停配置文件 ===\n")
            f.write("# token 由 update_token.py 自动更新\n")
            f.write("# games 列表请按需修改（多个游戏用英文逗号分隔）\n\n")
            config.write(f)
        print(f"Token 已更新到: {CONFIG_PATH}")
    except Exception as e:
        print(f"写入 config.ini 失败: {e}")
        return False

    return True

def main():
    print("自动更新雷神 Token...")
    
    log_file = find_latest_log()
    if not log_file:
        return False

    token = extract_token_from_file(log_file)
    if token:
        success = update_config_ini(token)
        if success:
            print("Token 更新完成")
            return True
        else:
            return False
    else:
        print("未找到有效 Token，跳过更新")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)