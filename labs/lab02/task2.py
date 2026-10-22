import argparse
import csv
import json
import logging
import re
from collections import defaultdict
from pathlib import Path

logger = logging.getLogger(__name__)

IP_PATTERN = re.compile(
    r"^(Any|((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)(/(3[0-2]|[1-2]?[0-9]))?)$",
    re.IGNORECASE,
)


def is_valid_ip(ip_str: str) -> bool:
    """Перевіряє, чи коректно написана IP-адреса."""
    return bool(IP_PATTERN.match(ip_str.strip()))


def load_rules(file_path: Path) -> list:
    """Зчитує список правил з JSON або CSV файлу."""
    if not file_path.exists():
        logger.error("Файл %s не знайдено.", file_path)
        return []

    rules = []
    if file_path.suffix.lower() == ".json":
        with open(file_path, "r", encoding="utf-8") as f:
            rules = json.load(f)
    elif file_path.suffix.lower() == ".csv":
        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rules.append(row)
    else:
        logger.error("Підтримуються лише .json та .csv")

    return rules


def audit_firewall_rules(rules: list, check_conflicts: bool) -> list:
    """Аналіз правил на помилки, дублікати, конфлікти та ризики."""
    invalid_ips = 0
    high_risk_rules = []

    rules_map = defaultdict(list)
    cleaned_rules = []

    for rule in rules:
        r_id = rule.get("id", "?")
        src = rule.get("source", "Any").strip()
        dst = rule.get("destination", "Any").strip()
        port = str(rule.get("port", "Any")).strip()
        action = rule.get("action", "ALLOW").strip().upper()

        if not is_valid_ip(src) or not is_valid_ip(dst):
            invalid_ips += 1
            logger.debug("Некоректний IP у правилі #%s: Src=%s, Dst=%s", r_id, src, dst)
            continue

        if action == "ALLOW":
            if port.upper() == "ANY":
                high_risk_rules.append(
                    f"Rule #{r_id}: ALLOW {src} -> {dst}:{port} (Unlimited exposure)"
                )
            elif src == "0.0.0.0/0" or src.upper() == "ANY":
                if port == "22":
                    high_risk_rules.append(
                        f"Rule #{r_id}: ALLOW {src} -> {dst}:{port} (SSH publicly accessible)"
                    )
                else:
                    high_risk_rules.append(
                        f"Rule #{r_id}: ALLOW {src} -> {dst}:{port} (Exposed to internet)"
                    )

        key = (src, dst, port)
        rules_map[key].append({"id": r_id, "action": action})
        cleaned_rules.append(rule)

    conflicts = []
    duplicates = []

    if check_conflicts:
        for key, matching_rules in rules_map.items():
            if len(matching_rules) > 1:
                actions = [r["action"] for r in matching_rules]
                ids = [r["id"] for r in matching_rules]

                if "ALLOW" in actions and "DENY" in actions:
                    conflicts.append(
                        f"Rule #{ids[0]} conflicts with Rule #{ids[1]} for path {key[0]} -> {key[1]}:{key[2]}"
                    )
                elif len(set(actions)) == 1:
                    duplicates.append(
                        f"Rules {ids} are duplicates for path {key[0]} -> {key[1]}:{key[2]}"
                    )

    print("\n=== Firewall Configuration Audit Report ===")
    print(f"Invalid IP Formats : {invalid_ips}")
    print(f"Conflicting Rules  : {len(conflicts)} conflicts found")
    print(f"Duplicate Rules    : {len(duplicates)} duplicates found")
    print(f"High-Risk Rules    : {len(high_risk_rules)} dangerous ALLOW rules")

    if conflicts or high_risk_rules:
        print("\n=== Critical Findings ===")
        for c in conflicts:
            print(f"[CONFLICT] {c}")
        for h in high_risk_rules:
            print(f"[HIGH-RISK] {h}")

    return cleaned_rules


def setup_logger(level_name: str):
    """Налаштовує формат стандартного логера."""
    numeric_level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(level=numeric_level, format="[%(levelname)s] %(message)s")


def main():
    parser = argparse.ArgumentParser(description="Firewall Rules Configuration Auditor")
    parser.add_argument(
        "--rules-file", type=str, required=True, help="Шлях до файлу з правилами"
    )
    parser.add_argument(
        "--output", type=str, required=True, help="Шлях для збереження звіту"
    )
    parser.add_argument(
        "--check-conflicts", action="store_true", help="Шукати конфлікти"
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )

    args = parser.parse_args()

    setup_logger(args.log_level)

    file_path = Path(args.rules_file)
    out_path = Path(args.output)

    logger.info("Parsing firewall rules from %s...", file_path)

    rules = load_rules(file_path)

    if not rules:
        logger.error("Не вдалося завантажити правила або файл порожній.")
        return

    logger.info(
        "Total rules parsed: %d. Validating IP syntax and rule logic...", len(rules)
    )

    cleaned_rules = audit_firewall_rules(rules, args.check_conflicts)

    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(cleaned_rules, f, indent=4)
        logger.info("Security report successfully exported to %s", out_path)
    except OSError as e:
        logger.error("Помилка при збереженні звіту: %s", e)


if __name__ == "__main__":
    main()
