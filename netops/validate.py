"""Validation de network.yaml (étape « shift-left » : on détecte les erreurs AVANT le déploiement)."""
import ipaddress
import sys
from pathlib import Path

import yaml

KNOWN_VENDORS = {"mikrotik", "vyos", "openwrt", "opnsense", "cisco", "arista"}
MGMT_PORTS = {22, 23, 80, 8291}  # SSH, Telnet, HTTP, Winbox : jamais ouverts depuis le WAN


def load(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def validate(data):
    """Retourne la liste des erreurs (liste vide = fichier valide)."""
    errors = []
    names, hosts = set(), set()
    seen_ips = {}

    for dev in data.get("devices", []):
        name = dev.get("name", "?")
        if name in names:
            errors.append(f"[{name}] nom d'équipement en double")
        names.add(name)

        if dev.get("vendor") not in KNOWN_VENDORS:
            errors.append(f"[{name}] constructeur inconnu : {dev.get('vendor')}")

        try:
            ipaddress.ip_address(dev.get("host", ""))
        except ValueError:
            errors.append(f"[{name}] adresse de gestion invalide : {dev.get('host')}")
        if dev.get("host") in hosts:
            errors.append(f"[{name}] adresse de gestion déjà utilisée : {dev['host']}")
        hosts.add(dev.get("host"))

        for itf in dev.get("interfaces", []):
            try:
                ip = ipaddress.ip_interface(itf["address"])
            except (ValueError, KeyError):
                errors.append(f"[{name}] IP invalide sur {itf.get('name')} : {itf.get('address')}")
                continue
            if ip.ip in seen_ips:
                errors.append(
                    f"[{name}] IP {ip.ip} déjà utilisée par {seen_ips[ip.ip]}"
                )
            seen_ips[ip.ip] = f"{name}/{itf['name']}"

        subnets = []
        for itf in dev.get("interfaces", []):
            try:
                subnets.append(ipaddress.ip_interface(itf["address"]).network)
            except (ValueError, KeyError):
                pass
        for route in dev.get("routes", []):
            try:
                ipaddress.ip_network(route["dst"])
                gw = ipaddress.ip_address(route["gateway"])
            except (ValueError, KeyError):
                errors.append(f"[{name}] route invalide : {route}")
                continue
            if not any(gw in net for net in subnets):
                errors.append(
                    f"[{name}] passerelle {gw} injoignable (aucune interface dans son réseau)"
                )

    for rule in data.get("firewall_rules", []):
        rname = rule.get("name", "?")
        if rule.get("action") not in ("accept", "drop"):
            errors.append(f"[règle {rname}] action invalide : {rule.get('action')}")
        if (
            rule.get("action") == "accept"
            and rule.get("src") == "wan"
            and rule.get("port") in MGMT_PORTS
        ):
            errors.append(f"[règle {rname}] port d'administration ouvert depuis le WAN")
        if (
            rule.get("action") == "accept"
            and rule.get("src") == "any"
            and rule.get("dst") == "any"
        ):
            errors.append(f"[règle {rname}] règle « tout autoriser » interdite")

    rules = data.get("firewall_rules", [])
    if not rules or rules[-1].get("action") != "drop" or rules[-1].get("src") != "any":
        errors.append("la dernière règle doit être un « refus par défaut » (default deny)")

    return errors


def evaluate_flow(rules, src, dst, protocol, port):
    """Première règle qui correspond gagne (comme un vrai pare-feu)."""
    for r in rules:
        if (
            r["src"] in (src, "any")
            and r["dst"] in (dst, "any")
            and r["protocol"] in (protocol, "any")
            and r["port"] in (port, "any")
        ):
            return r["action"]
    return "drop"


def run_flow_tests(data):
    errors = []
    for t in data.get("flow_tests", []):
        got = evaluate_flow(data["firewall_rules"], t["src"], t["dst"], t["protocol"], t["port"])
        if got != t["expect"]:
            errors.append(
                f"[flux] {t['src']}->{t['dst']} {t['protocol']}/{t['port']} : "
                f"attendu {t['expect']}, obtenu {got}"
            )
    return errors


def main(argv):
    path = argv[1] if len(argv) > 1 else "network.yaml"
    data = load(path)
    errors = validate(data) + run_flow_tests(data)
    if errors:
        print(f"ÉCHEC : {len(errors)} erreur(s) dans {path}")
        for e in errors:
            print("  -", e)
        return 1
    print(f"OK : {path} est valide ({len(data['devices'])} équipements, "
          f"{len(data['firewall_rules'])} règles, {len(data.get('flow_tests', []))} tests de flux)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
