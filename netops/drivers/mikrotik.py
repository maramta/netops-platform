"""Driver MikroTik RouterOS v7 via l'API REST (TP 5).

Rappel RouterOS REST : GET = lire, PUT = créer, PATCH = modifier, DELETE = supprimer.
"""
import os

import requests

from .base import Action, Driver


class MikroTikDriver(Driver):
    def __init__(self, device, session=None, verify=False, timeout=10):
        super().__init__(device)
        self.base = f"https://{device['host']}/rest"
        self.timeout = timeout
        if session is None:
            session = requests.Session()
            # Identifiants lus dans l'environnement (.env), JAMAIS dans le dépôt Git.
            session.auth = (
                os.environ.get("MIKROTIK_USER", "admin"),
                os.environ.get("MIKROTIK_PASSWORD", ""),
            )
            session.verify = verify  # CHR de lab : certificat auto-signé. En production : True.
        self.s = session

    # ---- HTTP -------------------------------------------------------------
    def _req(self, method, path, **kw):
        r = self.s.request(method, f"{self.base}{path}", timeout=self.timeout, **kw)
        r.raise_for_status()
        return r.json() if r.content else None

    # ---- état réel --------------------------------------------------------
    def get_state(self):
        return {
            "addresses": self._req("GET", "/ip/address"),
            "routes": self._req("GET", "/ip/route"),
        }

    # ---- plan : désiré - réel --------------------------------------------
    def plan(self):
        state = self.get_state()
        actions = []

        have = {(a["address"], a["interface"]): a[".id"] for a in state["addresses"]}
        want = {(i["address"], i["name"]): i for i in self.device.get("interfaces", [])}
        for (addr, itf), i in want.items():
            if (addr, itf) not in have:
                actions.append(Action(
                    "create", "address", f"{addr} sur {itf}",
                    {"address": addr, "interface": itf, "comment": i.get("comment", "netops")},
                ))
        # On ne supprime que ce que NOUS gérons (comment commençant par « netops » ou connu)
        for (addr, itf), ref in have.items():
            if (addr, itf) not in want and _managed(state["addresses"], ref):
                actions.append(Action("delete", "address", f"{addr} sur {itf}", ref=ref))

        have_r = {(r["dst-address"], r.get("gateway")): r[".id"]
                  for r in state["routes"] if r.get("static") == "true"}
        want_r = {(r["dst"], r["gateway"]) for r in self.device.get("routes", [])}
        for dst, gw in want_r:
            if (dst, gw) not in have_r:
                actions.append(Action(
                    "create", "route", f"{dst} via {gw}",
                    {"dst-address": dst, "gateway": gw, "comment": "netops"},
                ))
        for (dst, gw), ref in have_r.items():
            if (dst, gw) not in want_r:
                actions.append(Action("delete", "route", f"{dst} via {gw}", ref=ref))
        return actions

    # ---- exécution --------------------------------------------------------
    def apply(self, actions):
        paths = {"address": "/ip/address", "route": "/ip/route"}
        for a in actions:
            if a.op == "create":
                self._req("PUT", paths[a.kind], json=a.payload)
            elif a.op == "delete":
                self._req("DELETE", f"{paths[a.kind]}/{a.ref}")


def _managed(addresses, ref):
    """Une adresse est « à nous » si son commentaire n'est pas vide (posée par NetOps)."""
    for a in addresses:
        if a[".id"] == ref:
            return bool(a.get("comment"))
    return False
