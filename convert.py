import urllib.request
import yaml
import subprocess
import os

URL = "https://tv.gooodies.bid/p/routing/gooodies-clash-override-cn.yaml"
OUT_DIR = "mrs"
os.makedirs(OUT_DIR, exist_ok=True)

# 1. 下载远程配置
req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req, timeout=30) as resp:
    data = yaml.safe_load(resp.read().decode('utf-8'))

domains = set()
ipcidrs = set()
other_rules = []

# 2. 提取 rules 列表中的规则（兼容 override 常见的 rules / +rules 键名）
rules = data.get('rules') or data.get('+rules') or []
for rule in rules:
    parts = [p.strip() for p in str(rule).split(',')]
    if len(parts) < 2:
        continue
    r_type, r_val = parts[0].upper(), parts[1]
    
    if r_type == 'DOMAIN':
        domains.add(r_val)
    elif r_type == 'DOMAIN-SUFFIX':
        domains.add(f"+.{r_val}")
    elif r_type in ('IP-CIDR', 'IP-CIDR6'):
        ipcidrs.add(r_val)
    else:
        other_rules.append(rule)

# 3. 写入中间文件并调用 mihomo 编译为 .mrs
if domains:
    with open("domain.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(domains)))
    subprocess.run(["./mihomo", "convert-ruleset", "domain", "text", "domain.txt", f"{OUT_DIR}/cn-domain.mrs"], check=True)

if ipcidrs:
    with open("ipcidr.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(ipcidrs)))
    subprocess.run(["./mihomo", "convert-ruleset", "ipcidr", "text", "ipcidr.txt", f"{OUT_DIR}/cn-ipcidr.mrs"], check=True)

# 4. 保存无法转为 .mrs 的规则（如 PROCESS-NAME / DOMAIN-KEYWORD）
if other_rules:
    with open(f"{OUT_DIR}/other-rules.yaml", "w", encoding="utf-8") as f:
        yaml.dump({"payload": other_rules}, f, allow_unicode=True)
