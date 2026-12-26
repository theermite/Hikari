"""Les programmes qu'une ligne de commande LANCE vraiment, bash ou PowerShell, avec leurs arguments.

`shell_parse` refuse de lire ce qu'il ne comprend pas, et ses appelants doivent alors refuser : trop dur pour un contrôle d'accès, où
8,7 % des vrais appels au serveur lui échappaient (relecture du 2026-12-25). Ici rien n'est illisible : on efface le texte cité, on garde le code.
  - une chaîne citée est un seul mot, sauf si un interpréteur l'exécute (`bash -c`, `ssh hôte`, `eval`) ;
  - `$(…)` et les accents graves sont du code, même entre guillemets doubles ;
  - un guillemet jamais refermé laisse la suite lue comme du code : dans le doute on voit trop, jamais trop peu.
LIMITES : un programme rangé dans une variable (`$C hôte`), dans un alias, dans un script appelé, ou lancé par `find -exec`, n'est pas vu.
Une entrée tordue (des centaines de `"$(` imbriqués) peut être lente ou lever RecursionError : l'appelant l'intercepte.
"""

from __future__ import annotations

import re

COQUILLES = {"bash", "sh", "zsh", "dash", "pwsh", "powershell", "cmd", "eval", "ssh"}
_ENVELOPPES = {"timeout", "sudo", "env", "nohup", "exec", "command", "time", "nice", "wsl", "xargs", "npx", "stdbuf", "winpty", "setsid"}
_RELAIS = {"cmd", "powershell", "pwsh"}           # `cmd /c programme` : le vrai programme suit l'option
_MOTS_CLES = {"if", "then", "else", "elif", "while", "until", "do", "!", "&", "="}
_SEPARATEUR = re.compile(r"[\n;|&(){}`]")
_AFFECTATION = re.compile(r"\$?[\w:]+\+?=")
_HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1")


def _nom(mot: str) -> str:
    return re.sub(r"\.exe$", "", mot.replace("\\", "/").rsplit("/", 1)[-1].lower())


def _derriere_l_enveloppe(mots: list[str], i: int) -> int:
    """L'indice du programme après `timeout -s KILL 20`, `sudo -u jay`, `env A=1`."""
    while i < len(mots) and (mots[i].startswith("-") or re.match(r"[\d.]+[smhd]?$|\w+=|\$", mots[i])):
        court = re.match(r"-\w$", mots[i])
        i += 1
        if court and i + 1 < len(mots) and re.match(r"[A-Za-z]", mots[i]) and _nom(mots[i]) not in COQUILLES | _ENVELOPPES:
            i += 1                                   # la valeur de l'option : `-s KILL`, `-u jay`
    return i


def _apres_l_option(mots: list[str], i: int) -> int:
    """L'indice de ce que `cmd /c` ou `powershell -Command` lance, ou 0 quand rien ne suit (la chaîne citée arrive après)."""
    for j in range(i + 1, len(mots) - 1):
        if re.fullmatch(r"/c|-c|-command", mots[j].lower()):
            return j + 1
    return 0


def programme(mots: list[str]) -> tuple[str, list[str]]:
    """(programme, arguments) d'une commande simple ; ("", []) quand elle ne lance rien."""
    i = 0
    while i < len(mots):
        nom = _nom(mots[i])
        if nom == "command" and mots[i + 1:i + 2] in (["-v"], ["-V"]):
            return "", []                            # demande si le programme existe, ne le lance pas
        if re.fullmatch(r"\d*[<>]+", mots[i]):       # `< fichier programme` : la redirection peut venir devant
            i += 2
        elif re.match(r"\d*[<>]+[^<>]", mots[i]):    # la même, collée : `2>/dev/null programme`
            i += 1
        elif nom in _RELAIS and (saut := _apres_l_option(mots, i)):
            i = saut
        elif nom in _ENVELOPPES:
            i = _derriere_l_enveloppe(mots, i + 1)
        elif nom in _MOTS_CLES or mots[i + 1:i + 2] == ["="]:
            i += 1
        elif colle := _AFFECTATION.match(mots[i]):
            valeur = mots[i][colle.end():]           # `$r=ssh hôte` lance ssh en PowerShell, `A=ssh hôte` lance hôte en bash
            if mots[i].startswith("$") and valeur:
                return _nom(valeur), mots[i + 1:]
            i += 1
        else:
            return nom, mots[i + 1:]
    return "", []


class _Lecteur:
    """Réécrit une commande en ne gardant que le code : le texte cité devient un seul mot inerte."""

    def __init__(self, texte: str) -> None:
        plat = re.sub(r"\$\{[#!]?(\w+)[^}\n]{0,300}\}", r"$\1", texte.replace("\r\n", "\n"))
        self.t = plat.replace("\\\n", " ").replace(" `\n", " ")     # suites de ligne, bash puis PowerShell
        self.i = 0
        self.morceaux: list[str] = []                # la sortie, par morceaux : une chaîne rallongée lettre à lettre serait lente
        self.segment = ""                            # la commande simple en cours
        self.attendus: list[tuple[str, bool, bool]] = []

    def _ecrire(self, texte: str) -> None:
        self.morceaux.append(texte)
        self.segment = _SEPARATEUR.split(self.segment + texte)[-1]
        if len(self.segment) > 2000:                 # le programme est au début, l'option qui précède une chaîne à la fin : le milieu ne sert pas
            self.segment = f"{self.segment[:600]} {self.segment[-200:]}"

    def _interprete(self) -> bool:
        """La chaîne qui commence ici est-elle du code pour le programme en cours ?"""
        nom, args = programme(self.segment.split())
        if nom in ("eval", "ssh"):
            return True
        return nom in COQUILLES and bool(args) and bool(re.match(r"(-\w*c|-command|/c)$", args[-1].lower()))

    def _citation(self, guillemet: str) -> None:
        fin = self._fermeture(guillemet)
        if fin < 0:
            self._ecrire(" \n")                      # jamais refermé : la suite se lit comme du code
            self.i += 1
            return
        contenu, self.i = self.t[self.i + 1:fin], fin + 1
        inerte = re.sub(r"[\s;|&(){}`#'\"]", "_", contenu)
        avant = self.segment
        if self._interprete():                       # l'hôte cité (`ssh "$H" "…"`) reste aussi un argument
            self._ecrire("\n" + squelette(contenu.replace('\\"', '"')) + "\n" + avant + inerte)
            return
        code = "" if guillemet == "'" else substitutions(contenu)
        self._ecrire(inerte + (f"\n{code}\n{avant}{inerte}" if code else ""))

    def _fermeture(self, guillemet: str) -> int:
        if guillemet == "'":
            return self.t.find("'", self.i + 1)
        j, profondeur = self.i + 1, 0
        while j < len(self.t):
            c = self.t[j]
            if c == "\\":
                j += 1
            elif self.t.startswith("$(", j):
                profondeur += 1
            elif profondeur and c == ")":
                profondeur -= 1
            elif c == '"' and not profondeur:
                return j
            j += 1
        return self.t.find('"', self.i + 1) if profondeur else -1

    def _fin_de_ligne(self) -> None:
        self.i += 1
        for delimiteur, execute, cite in self.attendus:
            fin = re.compile(rf"^[ \t]*{delimiteur}[ \t]*$", re.M).search(self.t, self.i)
            if not fin:
                continue                             # ce n'était pas un texte intégré (`1<<A`)
            corps, self.i = self.t[self.i:fin.start()], fin.end()
            self._ecrire("\n" + (squelette(corps) if execute else "" if cite else substitutions(corps)))
        self.attendus = []
        self._ecrire("\n")

    def _texte_integre(self) -> bool:
        m = _HEREDOC.match(self.t, self.i)
        if not m or self.t[self.i - 1:self.i] == "<":
            return False
        execute = programme(self.segment.split())[0] in COQUILLES or "bounded_run.py" in self.segment   # notre lanceur borné passe à bash
        self.attendus.append((m[2], execute, bool(m[1])))
        self.i = m.end()
        return True

    def _un_pas(self) -> None:
        c = self.t[self.i]
        if c in "'\"":
            self._citation(c)
        elif c == "\n":
            self._fin_de_ligne()
        elif c == "#" and (not self.segment or self.segment[-1] in " \t"):
            fin = self.t.find("\n", self.i)
            self.i = fin if fin >= 0 else len(self.t)
        elif c == "\\" and self.t[self.i + 1:self.i + 2] in tuple("'\";|&()`"):
            self._ecrire("_")
            self.i += 2
        elif not (c == "<" and self._texte_integre()):
            suite = re.compile(r"[^'\"\n#\\<;|&(){}`]+").match(self.t, self.i)
            mot = suite[0] if suite else c
            self._ecrire(mot)
            self.i += len(mot)

    def lire(self) -> str:
        while self.i < len(self.t):
            self._un_pas()
        return "".join(self.morceaux)


def squelette(texte: str) -> str:
    return _Lecteur(texte).lire()


def substitutions(texte: str) -> str:
    """Le code des `$(…)` et accents graves d'un texte par ailleurs inerte."""
    morceaux, i = [], 0
    while (debut := texte.find("$(", i)) >= 0:
        j, profondeur = debut + 2, 1
        while j < len(texte) and profondeur:
            profondeur += {"(": 1, ")": -1}.get(texte[j], 0)
            j += 1
        morceaux.append(squelette(texte[debut + 2:j - (not profondeur)]))
        i = j
    morceaux += [squelette(m) for m in re.findall(r"(?<!\\)`([^`]*)`", texte)]
    return "\n".join(morceaux)


def commandes(texte: str) -> list[tuple[str, list[str]]]:
    """Chaque (programme, arguments) que la ligne lance."""
    lues = (programme(segment.split()) for segment in _SEPARATEUR.split(squelette(texte)))
    return [(nom, args) for nom, args in lues if nom]
