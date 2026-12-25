"""Le dossier où en est une commande shell, segment après segment: une parenthèse fermée ou `popd` ramène au dossier d'avant.

Sans cela, `(cd copie && pytest); git commit` attribuait le commit à la copie, et le dépôt n'était plus protégé (relecture du
2026-12-24). `{ …; }` ne crée pas de sous-shell: le dossier y est gardé, comme dans un vrai shell.
LIMITES ÉCRITES: un `cd` dans un tube (`cd x | cat`) ou en arrière-plan (`cd x &`) est compté comme un `cd` ordinaire.
[TOOLBOX] cherché: worktree, sous-shell, popd -> rien
"""

from __future__ import annotations


class DossierCourant:
    def __init__(self, depart: str) -> None:
        self.cwd = depart
        self.pile: list[str] = []                             # `pushd` / `popd`
        self.ouverts: list[tuple[int, str, list[str]]] = []   # sous-shells: (parenthèse, dossier et pile d'avant)

    def entrer(self, sous_shells: tuple[int, ...]) -> str:
        """Le dossier au début d'un segment pris dans ces parenthèses (la plus large d'abord)."""
        while self.ouverts and self.ouverts[-1][0] not in sous_shells:
            _, self.cwd, self.pile = self.ouverts.pop()
        connus = {numero for numero, _, _ in self.ouverts}
        self.ouverts += [(n, self.cwd, list(self.pile)) for n in sous_shells if n not in connus]
        return self.cwd

    def apres(self, programme: str, cwd: str) -> None:
        """Le dossier que laisse la commande: `cwd`, sauf `popd` qui reprend le précédent."""
        if programme == "pushd":
            self.pile.append(self.cwd)
        self.cwd = self.pile.pop() if programme == "popd" and self.pile else cwd
