"""Interface commune : un driver par constructeur, la même API pour tous.

Principe déclaratif : on donne l'ÉTAT DÉSIRÉ, le driver calcule la différence
avec l'état réel (plan) puis l'applique (apply). Relancer deux fois ne change
rien : c'est l'idempotence.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    op: str            # "create" ou "delete"
    kind: str          # "address", "route"...
    detail: str        # description lisible
    payload: dict | None = None
    ref: str | None = None   # identifiant de l'objet sur l'équipement (pour delete)

    def __str__(self):
        return f"{self.op.upper():6} {self.kind:8} {self.detail}"


class Driver(ABC):
    def __init__(self, device: dict):
        self.device = device
        self.name = device["name"]

    @abstractmethod
    def get_state(self) -> dict:
        """Lit l'état réel de l'équipement."""

    @abstractmethod
    def plan(self) -> list[Action]:
        """Compare état désiré (network.yaml) et état réel."""

    @abstractmethod
    def apply(self, actions: list[Action]) -> None:
        """Exécute les actions."""

    def sync(self, dry_run: bool = True) -> list[Action]:
        actions = self.plan()
        if not dry_run:
            self.apply(actions)
        return actions
