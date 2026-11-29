# NetOps Platform

Le réseau d'une entreprise (siège + agence) géré **comme du code** : un seul fichier
`network.yaml` décrit tout, Git trace chaque changement, la CI le valide, des drivers Python
l'appliquent sur les équipements.

## Flux de travail

```
network.yaml  ──PR──►  CI (validation + tests de flux + tests drivers)  ──merge──►  déploiement
     ▲                                                                                  │
     └──────────── détection de dérive (drift) ◄── lecture de l'état réel ◄─────────────┘
```

## Utilisation

```bash
pip install -r requirements.txt
cp .env.example .env            # puis remplir (jamais commité)
python -m netops.validate network.yaml     # valider
python -m netops.cli plan                  # voir ce qui changerait (dry-run)
python -m netops.cli apply --device r-siege
python -m pytest -q                        # tests (sans VM, avec un faux routeur)
```

## Avancement et couverture des modules

| Phase | Contenu | État | TP couverts |
|---|---|---|---|
| 0 | Dépôt, `.gitignore`, secrets, CODEOWNERS, CI | fait | 1–4 |
| 1 | `network.yaml`, validation, tests de flux firewall | fait | 15 (partie validation) |
| 2 | Interface `Driver` + driver MikroTik REST idempotent | fait | 5, 12 (principe) |
| 3 | Drivers VyOS, OpenWrt (ubus), Netmiko + orchestration Nornir | à faire | 8, 12, 13, 14 |
| 4 | Déploiement CI/CD sur runner auto-hébergé | à faire | 15 |
| 5 | SOAR (webhook → OPNsense) et scanner de conformité | à faire | 17, 19 |
| Option | Cisco YANG/NETCONF, NetBird, Kubernetes | optionnel | 9, 10, 16, 18 |

## Concepts clés démontrés

- **Source de vérité** et approche **déclarative** (état désiré)
- **Idempotence** : relancer `apply` deux fois ne change rien
- **Config drift** : un changement manuel est détecté puis corrigé
- **Shift-left** : les erreurs (IP en double, SSH ouvert depuis le WAN) sont bloquées avant déploiement
- **Secrets hors du dépôt** (`.env`)
