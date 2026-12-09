import os
import subprocess
import urllib.request
import yaml

URL = "https://tv.gooodies.bid/p/routing/gooodies-clash-override-cn.yaml"
OUT_DIR = "mrs"
MIHOMO_BIN = "./mihomo"

os.makedirs(OUT_DIR, exist_ok=True)


def fetch_yaml(url: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; MihomoRulesetConverter/1.0)"
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
    data = yaml.safe_load(raw)
    return data if isinstance(data, dict) else {}


def classify_target(target: str) -> str:
    t = target.strip().upper()
    if "TW" in t:
        return "tw"
    if "R2" in t:
        return "r2"
    if "DIRECT" in t:
        return "direct"
    return "other"


def normalize_domain_rule(rule: str) -> tuple[str, str] | None:
    """
    解析 Clash/Mihomo 规则行，返回 (分组名, mrs域名条目) 或 None。
    仅提取 DOMAIN 和 DOMAIN-SUFFIX。
    """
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

    target = parts[2] if len(parts) >= 3 else ""
    group = classify_target(target)
    return group, domain_entry


def build_mrs(group_name: str, domains: set[str]) -> str | None:
    if not domains:
        return None

    txt_path = f"{group_name}-domain.txt"
    mrs_path = os.path.join(OUT_DIR, f"gooodies-{group_name}-domain.mrs")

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
        raise FileNotFoundError(f"找不到 {MIHOMO_BIN}，请先在工作流中下载并解压 mihomo 内核。")

    data = fetch_yaml(URL)

    groups: dict[str, set[str]] = {
        "tw": set(),
        "r2": set(),
        "direct": set(),
        "other": set(),
    }

    rules = (
        data.get("prepend-rules")
        or data.get("rules")
        or data.get("+rules")
        or []
    )

    if not isinstance(rules, list):
        raise ValueError("目标 YAML 中的规则字段不是列表格式。")

    for rule in rules:
        parsed = normalize_domain_rule(rule)
        if parsed:
            group, domain_entry = parsed
            groups[group].add(domain_entry)

    generated = []
    for group_name, domains in groups.items():
        out_file = build_mrs(group_name, domains)
        if out_file:
            generated.append(out_file)

    if not generated:
        raise RuntimeError("未提取到任何可转换为 .mrs 的域名规则，请检查源 YAML 结构。")


if __name__ == "__main__":
    main()
