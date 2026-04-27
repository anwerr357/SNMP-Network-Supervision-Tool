# Superviseur Réseau SNMP

Un outil simple de supervision réseau développé en Python avec interface graphique, réalisé dans le cadre du cours *Administration et supervision des réseaux*.

---

## Présentation

L'outil utilise le **protocole SNMP** pour interroger des équipements réseau (routeurs, commutateurs, serveurs) et afficher leur état en temps réel. Il prend en charge le scan de sous-réseau, l'interrogation individuelle d'un équipement, le rafraîchissement automatique et la génération de rapports aux formats HTML, PDF et CSV.

---

## Architecture

```
snmp_supervision_python/
├── main.py               # Point d'entrée
├── config.py             # Paramètres persistants (JSON)
├── snmp_engine.py        # Logique SNMP GET / WALK
├── scanner.py            # Balayage ping + découverte SNMP
├── report.py             # Générateur de rapports HTML / PDF / CSV
└── gui/
    ├── app.py            # Fenêtre principale, thème, raccourcis clavier
    ├── dashboard.py      # Tableau des équipements, contrôles de scan, menu contextuel
    ├── device_view.py    # Détail d'un équipement + tableau des interfaces
    ├── report_view.py    # Onglet de génération des rapports
    └── settings_dialog.py# Boîte de dialogue des paramètres
```

---

## Fonctionnement

### 1. Moteur SNMP (`snmp_engine.py`)

Encapsule la bibliothèque `puresnmp` (asynchrone en interne) derrière une **API synchrone** grâce à `asyncio.run()`. Trois fonctions publiques couvrent tous les besoins :

- `snmp_get(host, oid, ...)` — récupère la valeur d'un OID unique
- `snmp_get_multi(host, oids, ...)` — récupère plusieurs OIDs en un seul appel
- `snmp_walk(host, oid, ...)` — parcourt un sous-arbre OID (utilisé pour `ifTable`)

Les noms symboliques (`sysName`, `sysUpTime`, etc.) sont résolus en OIDs numériques via une table de correspondance. Les erreurs sont converties en exceptions typées (`SNMPTimeout`, `SNMPError`) afin que l'interface puisse les traiter proprement sans planter.

### 2. Scanner réseau (`scanner.py`)

La découverte se fait en deux étapes par équipement :

1. **Ping** (via `ping3`) — détermine si l'hôte est joignable
2. **SNMP GET** sur `sysName` — confirme l'accès SNMP et récupère les informations système

Un `ScanSession` lance la découverte dans un `ThreadPoolExecutor` (jusqu'à 50 fils d'exécution) en arrière-plan, et transmet les résultats à l'interface via trois callbacks : `on_result`, `on_progress` et `on_done`. Cela maintient l'interface réactive pendant un scan complet d'un `/24` (254 hôtes). Le scan peut être annulé en cours d'exécution.

Chaque hôte découvert est représenté par un dataclass `DeviceStatus` qui contient son IP, son état de joignabilité, les champs SNMP (nom, uptime, localisation, contact, description) et un `status_label` calculé ("Up" / "No SNMP" / "Unreachable").

### 3. Interface graphique (`gui/`)

Construite avec **Tkinter** et `ttk`, en utilisant le thème `clam` avec une palette sombre personnalisée.

La **sécurité des fils d'exécution** est gérée par une `queue.Queue` : les fils de travail appellent `app.post(callback, *args)` et une boucle `after()` répétée vide la file dans le fil principal. C'est le patron standard pour éviter les accès concurrents à Tkinter.

| Onglet | Rôle |
|---|---|
| Tableau de bord | Contrôles de scan, tableau des équipements (lignes colorées), menu contextuel, rafraîchissement automatique |
| Détail équipement | Informations système complètes + tableau des interfaces (SNMP WALK sur `ifTable`) |
| Rapports | Génération de rapports HTML / PDF / CSV, ouverture des fichiers |

**Raccourcis clavier** : `F5` scan · `Échap` arrêt · `Ctrl+G` générer rapport · `Ctrl+,` paramètres · `Ctrl+1/2/3` changer d'onglet.

### 4. Générateur de rapports (`report.py`)

Trois formats de sortie à partir de la même liste d'équipements :

- **HTML** — page au thème sombre avec cartes de synthèse et tableau coloré, rendu avec `Jinja2`
- **PDF** — document A4 avec bloc de synthèse et tableau des équipements, construit avec `reportlab`
- **CSV** — feuille de calcul UTF-8 avec 8 colonnes, utilisant le module standard `csv`

Tous les formats trient les équipements : Up → No SNMP → Unreachable.

### 5. Configuration persistante (`config.py`)

Les paramètres (sous-réseau, communauté, port, délai d'attente, intervalle de rafraîchissement, dossier de sortie) sont enregistrés dans `~/.snmp_supervisor.json` et chargés au démarrage. La barre d'outils et la boîte de dialogue des paramètres lisent et écrivent dans ce fichier, de sorte que les réglages ne sont jamais perdus entre les sessions.

---

## Installation

```bash
pip install -r requirements.txt
python3 main.py
```

**Dépendances :** `puresnmp`, `ping3`, `jinja2`, `reportlab`  
**Environnement :** Python 3.10+, Linux/macOS, affichage X11 (Tkinter)

---

## Utilisation

1. Saisir un sous-réseau (ex. `192.168.1.0/24`), la communauté SNMP et le port.
2. Cliquer sur **Scan** (ou appuyer sur `F5`) pour découvrir les équipements du sous-réseau.
3. Double-cliquer ou faire un clic droit sur une ligne pour afficher les détails ou ré-interroger l'équipement.
4. Aller dans l'onglet **Rapports** et cliquer sur **Générer le rapport** pour exporter les résultats.
5. Ouvrir **Fichier → Paramètres** (`Ctrl+,`) pour modifier les paramètres par défaut.

---

## Assistance par IA

Ce projet a été développé avec l'assistance de **Claude** (Anthropic) comme outil principal de développement — utilisé pour la génération de code, le débogage, la résolution des dépendances et les décisions d'architecture tout au long des six étapes d'implémentation.
