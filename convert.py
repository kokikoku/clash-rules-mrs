import os
import re
import subprocess
import time
import urllib.request
import yaml

URL = "https://tv.gooodies.bid/p/routing/gooodies-clash-override-cn.yaml"
OUT_DIR = "mrs"
MIHOMO_BIN = "./mihomo"

os.makedirs(OUT_DIR, exist_ok=True)


def fetch_yaml(url: str, retries: int = 3) -> dict:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/plain,text/yaml,application/yaml,*/*;q=0.9",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://tv.gooodies.bid/",
        "Cache-Control": "no-cache",
    }
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
            data = yaml.safe_load(raw)
            return data if isinstance(data, dict) else {}
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"拉取 YAML 失败 ({url}): {last_err}") from last_err


def sanitize_group_name(target: str) -> str:
    """
    动态将规则里的策略组名清洗为安全的文件名片段：
    例如 'Gooodies-TW' -> 'gooodies-tw'，'DIRECT' -> 'direct'
    """
    name = target.strip().lower()
    if not name:
        return "default"
    # 替换非字母数字和横杠的字符为 '-'
    name = re.sub(r"[^a-z0-9\-]+", "-", name).strip("-")
    if not name:
        return "default"
    # 如果原策略组名不带 gooodies- 前缀（如 DIRECT），统一加上前缀保持命名整齐
    return name if name.startswith("gooodies-") else f"gooodies-{name}"


def normalize_domain_rule(rule: str) -> tuple[str, str] | None:
    parts = [p.strip().strip("'\"") for p in str(rule).split(",")]
    if len(parts) < 2:
        return None

    r_type = parts[0].upper()
    r_val = parts[1].strip().strip(".").lower()
    if not r_val:
        return None

    if r_type == "DOMAIN":
        domain_entry = r_val
    elif r_type == "DOMAIN-SUFFIX":
        domain_entry = f"+.{r_val}"
    else:
        return None

    target = parts[2] if len(parts) >= 3 else "default"
    group_slug = sanitize_group_name(target)
    return group_slug, domain_entry


def build_mrs(group_slug: str, domains: set[str]) -> str | None:
    if not domains:
        return None

    txt_path = f"{group_slug}-domain.txt"
    mrs_path = os.path.join(OUT_DIR, f"{group_slug}-domain.mrs")

    sorted_domains = sorted(domains)
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted_domains) + "\n")

    try:
        subprocess.run(
            [MIHOMO_BIN, "convert-ruleset", "domain", "text", txt_path, mrs_path],
            check=True,
        )
    finally:
        if os.path.exists(txt_path):
            os.remove(txt_path)

    print(f"[OK] {mrs_path} <- {len(sorted_domains)} rules")
    return mrs_path


def main() -> None:
    if not os.path.exists(MIHOMO_BIN):
        raise FileNotFoundError(f"找不到 {MIHOMO_BIN}，请先下载 mihomo 内核。")

    data = fetch_yaml(URL)

    rules = (
        data.get("prepend-rules")
        or data.get("rules")
        or data.get("+rules")
        or []
    )

    if not isinstance(rules, list):
        raise ValueError("目标 YAML 中的规则字段不是列表格式。")

    # 动态按策略组归类
    groups: dict[str, set[str]] = {}
    for rule in rules:
        parsed = normalize_domain_rule(rule)
        if parsed:
            group_slug, domain_entry = parsed
            groups.setdefault(group_slug, set()).add(domain_entry)

    # 清理 mrs/ 目录下已废弃的旧文件名（防止改名后旧文件残留）
    expected_files = {f"{slug}-domain.mrs" for slug in groups if groups[slug]}
    for existing in os.listdir(OUT_DIR):
        if existing.endswith(".mrs") and existing not in expected_files:
            os.remove(os.path.join(OUT_DIR, existing))
            print(f"[DEL] Removed outdated {existing}")

    generated = []
    for group_slug, domains in sorted(groups.items()):
        out_file = build_mrs(group_slug, domains)
        if out_file:
            generated.append(out_file)

    if not generated:
        raise RuntimeError("未提取到任何可转换为 .mrs 的域名规则，请检查源 YAML 结构。")


if __name__ == "__main__":
    main()
