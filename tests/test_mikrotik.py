"""Tests du driver MikroTik avec un FAUX routeur (aucune VM nécessaire)."""
from netops.drivers import MikroTikDriver


class FakeResponse:
    def __init__(self, data):
        self._d = data
        self.content = b"x" if data is not None else b""

    def raise_for_status(self):
        pass

    def json(self):
        return self._d


class FakeRouter:
    """Imite l'API REST RouterOS en mémoire."""

    def __init__(self, addresses=None, routes=None):
        self.addresses = addresses or []
        self.routes = routes or []
        self.n = 0

    def request(self, method, url, timeout=None, json=None):
        path = url.split("/rest")[1]
        table = self.addresses if path.startswith("/ip/address") else self.routes
        if method == "GET":
            return FakeResponse(list(table))
        if method == "PUT":
            self.n += 1
            obj = dict(json, **{".id": f"*{self.n}"})
            if table is self.routes:
                obj["static"] = "true"
            table.append(obj)
            return FakeResponse(obj)
        if method == "DELETE":
            ref = path.rsplit("/", 1)[1]
            table[:] = [o for o in table if o[".id"] != ref]
            return FakeResponse(None)
        raise AssertionError(method)


DEVICE = {
    "name": "r-siege", "vendor": "mikrotik", "host": "192.0.2.1",
    "interfaces": [{"name": "ether2", "address": "10.10.1.1/24", "comment": "LAN"}],
    "routes": [{"dst": "10.20.0.0/24", "gateway": "10.10.1.2"}],
}


def test_plan_on_empty_router_creates_everything():
    drv = MikroTikDriver(DEVICE, session=FakeRouter())
    actions = drv.plan()
    assert [a.kind for a in actions] == ["address", "route"]


def test_apply_is_idempotent():
    router = FakeRouter()
    drv = MikroTikDriver(DEVICE, session=router)
    drv.sync(dry_run=False)
    assert drv.plan() == []          # 2e passage : rien à faire
    assert len(router.addresses) == 1 and len(router.routes) == 1


def test_drift_is_detected_and_corrected():
    router = FakeRouter()
    drv = MikroTikDriver(DEVICE, session=router)
    drv.sync(dry_run=False)
    router.addresses.append({".id": "*99", "address": "1.2.3.4/24",
                             "interface": "ether2", "comment": "hack"})
    actions = drv.plan()
    assert len(actions) == 1 and actions[0].op == "delete"
    drv.apply(actions)
    assert drv.plan() == []


def test_dry_run_changes_nothing():
    router = FakeRouter()
    MikroTikDriver(DEVICE, session=router).sync(dry_run=True)
    assert router.addresses == [] and router.routes == []
