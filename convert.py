import os
import subprocess
import urllib.request
import yaml

URL = "https://tv.gooodies.bid/p/routing/gooodies-clash-override-cn.yaml"
OUT_DIR = "mrs"
os.makedirs(OUT_DIR, exist_ok=True)

req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=30) as resp:
    data = yaml.safe_load(resp.read().decode("utf-8"))

groups = {
    "tw": set(),
    "r2": set(),
    "direct": set(),
}

rules = (
    data.get("prepend-rules")
    or data.get("rules")
    or data.get("+rules")
    or []
)

for rule in rules:
    parts = [p.strip() for p in str(rule).split(",")]
    if len(parts) < 3:
        continue
    r_type = parts[0].upper()
    r_val = parts[1]
    target = parts[2].upper()

    if r_type == "DOMAIN":
        domain_item = r_val
    elif r_type == "DOMAIN-SUFFIX":
        domain_item = f"+.{r_val}"
    else:
        continue

    if "TW" in target:
        groups["tw"].add(domain_item)
    elif "R2" in target:
        groups["r2"].add(domain_item)
    elif "DIRECT" in target:
        groups["direct"].add(domain_item)

for name, domains in groups.items():
    if not domains:
        continue
    txt_path = f"{name}-domain.txt"
    mrs_path = f"{OUT_DIR}/gooodies-{name}-domain.mrs"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(domains)) + "\n")
    subprocess.run(
        ["./mihomo", "convert-ruleset", "domain", "text", txt_path, mrs_path],
        check=True,
    )
    print(f"Generated {mrs_path} ({len(domains)} domains)")
