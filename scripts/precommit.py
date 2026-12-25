"""Check even force-added files, reading the Git index, never printing contents."""
import subprocess
from pathlib import PurePosixPath


def git(*args):
    return subprocess.check_output(["git", *args])


def check():
    files = git("ls-files", "-z", "--cached").decode().split("\0")
    for item in filter(None, files):
        path = PurePosixPath(item.lower())
        name = path.name
        if item == ".env.example":
            for line in git("show", ":.env.example").decode().splitlines():
                if line.startswith(("SECRET_KEY=", "POSTGRES_PASSWORD=")) and line.partition("=")[2].strip():
                    raise SystemExit("Nonempty credentials in .env.example")
            continue
        if (".env" in name or name.startswith(("id_rsa", "id_ed25519", "credentials.", "secrets."))
                or {"secrets", "reports", ".venv"} & set(path.parts)
                or ".sqlite" in name or path.suffix in {".db", ".key", ".pfx", ".pem", ".p12", ".dump", ".sarif"}):
            raise SystemExit("Sensitive or generated path in Git index")
    if git("ls-files", "--cached", "--ignored", "--exclude-standard"):
        raise SystemExit("Ignored file present in Git index")


if __name__ == "__main__":
    check()
