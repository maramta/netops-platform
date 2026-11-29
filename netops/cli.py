"""Commande principale :  python -m netops.cli plan|apply [--device r-siege]"""
import argparse
import sys

from .drivers import DRIVERS
from .validate import load, run_flow_tests, validate


def main(argv=None):
    p = argparse.ArgumentParser(prog="netops")
    p.add_argument("command", choices=["validate", "plan", "apply"])
    p.add_argument("--file", default="network.yaml")
    p.add_argument("--device", help="limiter à un équipement")
    args = p.parse_args(argv)

    data = load(args.file)
    errors = validate(data) + run_flow_tests(data)
    if errors:
        print("Fichier invalide, arrêt :")
        print("\n".join(f"  - {e}" for e in errors))
        return 1
    if args.command == "validate":
        print("OK")
        return 0

    for dev in data["devices"]:
        if args.device and dev["name"] != args.device:
            continue
        cls = DRIVERS.get(dev["vendor"])
        if cls is None:
            print(f"[{dev['name']}] pas encore de driver pour {dev['vendor']}, ignoré")
            continue
        actions = cls(dev).sync(dry_run=(args.command == "plan"))
        print(f"[{dev['name']}] {len(actions)} changement(s)")
        for a in actions:
            print("   ", a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
