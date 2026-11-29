import copy
from pathlib import Path

from netops.validate import load, run_flow_tests, validate

ROOT = Path(__file__).resolve().parent.parent
DATA = load(ROOT / "network.yaml")


def test_network_yaml_is_valid():
    assert validate(DATA) == []
    assert run_flow_tests(DATA) == []


def test_duplicate_ip_detected():
    d = copy.deepcopy(DATA)
    d["devices"][1]["interfaces"][0]["address"] = "10.10.1.1/24"
    assert any("déjà utilisée" in e for e in validate(d))


def test_invalid_ip_detected():
    d = copy.deepcopy(DATA)
    d["devices"][0]["interfaces"][0]["address"] = "10.10.1.999/24"
    assert any("IP invalide" in e for e in validate(d))


def test_wan_ssh_open_is_refused():
    d = copy.deepcopy(DATA)
    d["firewall_rules"].insert(
        0, {"name": "oups", "src": "wan", "dst": "fw", "protocol": "tcp", "port": 22, "action": "accept"}
    )
    assert any("administration ouvert" in e for e in validate(d))


def test_missing_default_deny():
    d = copy.deepcopy(DATA)
    d["firewall_rules"].pop()
    assert any("default deny" in e for e in validate(d))


def test_flow_regression_detected():
    d = copy.deepcopy(DATA)
    d["firewall_rules"].insert(
        0, {"name": "x", "src": "wan", "dst": "lan", "protocol": "tcp", "port": 3389, "action": "accept"}
    )
    assert any("3389" in e for e in run_flow_tests(d))
