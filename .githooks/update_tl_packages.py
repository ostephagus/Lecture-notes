"""Add to .github/tl_packages any TeX Live package that local builds have used.

Reads the Main.fls and *.log files left by your own builds, so it does not
compile anything: build a course before committing a new \\usepackage.

Packages are only ever added. Delete unused ones from the list by hand.
"""

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LIST = REPO / ".github" / "tl_packages"
HEADING = "# Added automatically by .githooks/update_tl_packages.py"

# Packages in an older local TeX Live which no longer exist in the latest one
# (CI uses the latest). Asking tlmgr for these would fail the install.
REMOVED_UPSTREAM = {"l3backend"}


def read_tlpdb(root):
    """Return (file path -> package, package -> dependencies)."""
    owner, depends, package = {}, {}, None
    with open(root / "tlpkg" / "texlive.tlpdb", encoding="utf-8", errors="replace") as db:
        for line in db:
            line = line.rstrip("\n")
            if line.startswith("name "):
                package = line[5:]
                depends[package] = []
            elif line.startswith("depend "):
                depends[package].append(line[7:])
            elif line.startswith(" ") and not package.startswith("00"):
                path = line.split()[0].replace("RELOC", "texmf-dist")
                owner[path.lower()] = package
    return owner, depends


def files_used(root):
    """Paths, relative to the TeX Live root, of the files local builds loaded."""
    prefix = root.as_posix().lower() + "/"
    in_log = re.compile(
        re.escape(prefix) + r"[\w./-]+?\.(?:sty|tex|def|cfg|clo|cls|fd|ldf|ini|pfb|enc)(?![\w])"
    )
    used = set()
    for fls in REPO.rglob("*.fls"):
        for line in fls.read_text(errors="replace").splitlines():
            path = line[6:].replace("\\", "/").lower()
            if line.startswith("INPUT ") and path.startswith(prefix):
                used.add(path[len(prefix):])
    # Logs list the fonts, and are all that externalised TikZ figures leave
    for log in REPO.rglob("*.log"):
        # TeX wraps long log lines, so join them before searching
        text = log.read_text(errors="replace").replace("\n", "").replace("\\", "/").lower()
        used.update(match[len(prefix):] for match in in_log.findall(text))
    return used


def installed_by(packages, depends):
    """The given packages together with everything they depend on."""
    seen, queue = set(), list(packages)
    while queue:
        package = queue.pop()
        if package not in seen:
            seen.add(package)
            queue.extend(depends.get(package, []))
    return seen


def main():
    root = Path(
        subprocess.check_output(["kpsewhich", "-var-value=TEXMFROOT"], text=True).strip()
    )
    owner, depends = read_tlpdb(root)

    text = LIST.read_text(encoding="utf-8")
    listed = re.sub(r"#.*", "", text).split()
    covered = installed_by(listed + ["scheme-infraonly"], depends) | REMOVED_UPSTREAM

    needed = {owner[path] for path in files_used(root) if path in owner}
    new = sorted(needed - covered)
    if not new:
        return

    if HEADING not in text:
        text = text.rstrip("\n") + "\n\n" + HEADING
    text = text.rstrip("\n") + "\n" + "\n".join(new) + "\n"
    LIST.write_text(text, encoding="utf-8", newline="\n")
    print("tl_packages: added " + ", ".join(new))


if __name__ == "__main__":
    main()
