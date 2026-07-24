import os
import getpass
import datetime
from pathlib import Path


def normalize_path(p):
    return os.path.abspath(os.path.expanduser(str(p)))


def is_subpath(child, parent):
    child = Path(child).absolute()
    parent = Path(parent).absolute()
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def sanitize_folder_name(name):
    name = str(name or "").strip().replace("/", "_").replace("\x00", "")
    name = "".join(ch for ch in name if ch != "\x00")
    if name in ("", ".", ".."):
        return "SaveGame"
    return name


def is_under_mnt(path):
    parts = Path(path).absolute().parts

    if len(parts) >= 2 and parts[1] == "mnt":
        return True

    if len(parts) >= 3 and parts[1] == "var" and parts[2] == "mnt":
        return True

    return False


def generalize_home(path):
    """
    Converte caminhos da home para /[home]/...

    Exemplos:
    /home/gabrielbaraglio/Saves/Jogo1 -> /[home]/Saves/Jogo1
    /var/home/gabrielbaraglio/Saves/Jogo1 -> /[home]/Saves/Jogo1
    """
    p = Path(path).expanduser().absolute()
    p_str = str(p)

    try:
        home_str = str(Path.home())
        if p_str == home_str:
            return "/[home]"

        prefix = home_str.rstrip("/") + "/"
        if p_str.startswith(prefix):
            rest = p_str[len(prefix):].strip("/")
            return "/[home]" + (f"/{rest}" if rest else "")
    except Exception:
        pass

    parts = p.parts

    # /var/home/usuario/...
    if len(parts) >= 4 and parts[1] == "var" and parts[2] == "home":
        rest = parts[4:]
        return "/[home]" + ("/" + "/".join(rest) if rest else "")

    # /home/usuario/...
    if len(parts) >= 3 and parts[1] == "home":
        rest = parts[3:]
        return "/[home]" + ("/" + "/".join(rest) if rest else "")

    return p_str


def get_restore_home():
    """
    Retorna a home usada na restauração.

    Prioridade:
    - /home/usuario, se existir
    - /home/usuario mesmo se não existir, mas /home existir
    - Path.home() como fallback
    """
    user = getpass.getuser()
    preferred = Path("/home") / user

    if preferred.exists():
        return preferred

    if Path("/home").exists():
        return preferred

    try:
        home = Path.home()
        if home.exists():
            return home
    except Exception:
        pass

    return preferred


def expand_home_token(path):
    """
    Expande /[home]/... para a home do usuário atual.
    """
    path = str(path)
    token = "/[home]"

    if path == token:
        return str(get_restore_home())

    if path.startswith(token + "/"):
        rest = path[len(token) + 1:]
        return str(get_restore_home() / rest)

    if path.startswith(token):
        rest = path[len(token):].lstrip("/")
        return str(get_restore_home() / rest)

    return path


def format_timestamp(name):
    try:
        dt = datetime.datetime.strptime(str(name), "%Y%m%d%H%M%S")
        return dt.strftime("%d/%m/%Y %H:%M:%S")
    except Exception:
        return str(name)