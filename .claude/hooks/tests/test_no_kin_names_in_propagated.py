# PAR-DEPOT
"""Aucun prénom de proche dans ce qui se propage vers des dépôts qui peuvent être publics.

Pourquoi : le script de propagation copie `.claude/` tel quel, y compris vers des dépôts
publics. Un prénom de proche, ou le nom de son profil, n'a rien à y faire (règle 07 § 5).
Le test rougit si un fichier propagé redit l'un de ces noms.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Les prénoms sont assemblés pour que ce fichier ne les porte pas en clair.
NOMS = ["A" + "nge", "profil-" + "an" + "ge"]
DOSSIERS = ["skills", "rules", "rules-ondemand", "agents"]
EXTENSIONS = {".md", ".py", ".json"}


def test_aucun_prenom_de_proche_dans_les_fichiers_propages():
    trouves = []
    for dossier in DOSSIERS:
        for fichier in (ROOT / dossier).rglob("*"):
            if fichier.suffix not in EXTENSIONS or not fichier.is_file():
                continue
            texte = fichier.read_text(encoding="utf-8", errors="ignore")
            for nom in NOMS:
                if nom in texte:
                    trouves.append(f"{fichier.relative_to(ROOT)} : {nom}")
    assert not trouves, "Prénom de proche dans un fichier propagé :\n" + "\n".join(trouves)
