import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
import zipfile
import ipaddress
import socket

from pathlib import Path

# ============================================================
# OPTIONAL LIBRARIES
# ============================================================

try:
    import requests
    from bs4 import BeautifulSoup
    HAS_WEB = True
except ImportError:
    HAS_WEB = False


# ============================================================
# SECURITY SETTINGS
# ============================================================

MAX_DOWNLOAD_SIZE = 50 * 1024 * 1024
MAX_FILE_READ = 10000
MAX_SEARCH_RESULTS = 50

FORBIDDEN_PATTERNS = [
    r":\(\)\s*\{\s*:\|\:&\s*\};:",
    r"mkfs\.",
    r"dd\s+if=.*of=/dev/",
    r">\s*/dev/sd[a-z]",
]

DANGEROUS_KEYWORDS = [
    "rm ",
    "rmdir",
    "del ",
    "rd ",
    "remove-item",
    "sudo ",
    "chmod ",
    "chown ",
    "mv ",
    "move ",
    "kill ",
    "taskkill",
    "shutdown",
    "reboot",
    "format ",
]


# ============================================================
# EXECUTOR
# ============================================================

class Executor:

    def __init__(self, safe_mode: bool = True):

        self.safe_mode = safe_mode

        self.headers = {
            "User-Agent": "Mozilla/5.0 (compatible; Executor/1.0)"
        }

        self.tools_map = {
            "get_system_info": self.get_system_info,
            "list_dir": self.list_dir,
            "search_files": self.search_files,
            "read_file": self.read_file,
            "write_file": self.write_file,
            "append_file": self.append_file,
            "delete_path": self.delete_path,
            "manage_zip": self.manage_zip,
            "web_search": self.web_search,
            "parse_webpage": self.parse_webpage,
            "download_file": self.download_file,
            "run_command": self.run_command,
            "run_python": self.run_python,
            "install_package": self.install_package,
        }

    # ========================================================
    # SCHEMAS
    # ========================================================

    def get_schemas(self) -> list:

        schemas = []

        descriptions = {
            "get_system_info": "Получить информацию об операционной системе",
            "list_dir": "Посмотреть содержимое директории",
            "search_files": "Найти файлы по шаблону",
            "read_file": "Прочитать текстовый файл",
            "write_file": "Создать или перезаписать файл",
            "append_file": "Добавить текст в файл",
            "delete_path": "Удалить файл или папку",
            "manage_zip": "Создать или распаковать ZIP",
            "web_search": "Поиск информации в интернете",
            "parse_webpage": "Получить текст веб-страницы",
            "download_file": "Скачать файл",
            "run_command": "Выполнить системную команду",
            "run_python": "Выполнить Python-код",
            "install_package": "Установить Python-библиотеку",
        }

        for name, description in descriptions.items():

            schemas.append({
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": {
                        "type": "object",
                        "properties": {},
                    },
                },
            })

        # Более подробные схемы аргументов

        parameters = {
            "list_dir": {
                "path": {"type": "string"}
            },

            "search_files": {
                "pattern": {"type": "string"},
                "root_dir": {"type": "string"}
            },

            "read_file": {
                "filepath": {"type": "string"}
            },

            "write_file": {
                "filepath": {"type": "string"},
                "content": {"type": "string"}
            },

            "append_file": {
                "filepath": {"type": "string"},
                "content": {"type": "string"}
            },

            "delete_path": {
                "path": {"type": "string"}
            },

            "manage_zip": {
                "action": {
                    "type": "string",
                    "enum": ["zip", "unzip"]
                },
                "source": {"type": "string"},
                "destination": {"type": "string"}
            },

            "web_search": {
                "query": {"type": "string"}
            },

            "parse_webpage": {
                "url": {"type": "string"},
                "css_selector": {"type": "string"}
            },

            "download_file": {
                "url": {"type": "string"},
                "save_path": {"type": "string"}
            },

            "run_command": {
                "command": {"type": "string"}
            },

            "run_python": {
                "code": {"type": "string"}
            },

            "install_package": {
                "package_name": {"type": "string"}
            },
        }

        for schema in schemas:

            name = schema["function"]["name"]

            if name in parameters:

                schema["function"]["parameters"]["properties"] = (
                    parameters[name]
                )

                schema["function"]["parameters"]["required"] = (
                    list(parameters[name].keys())
                )

        return schemas

    # ========================================================
    # EXECUTION
    # ========================================================

    def execute(self, name: str, args: dict) -> str:

        if name not in self.tools_map:

            return self.result({
                "error": f"Инструмент '{name}' не найден"
            })

        if not isinstance(args, dict):

            return self.result({
                "error": "Аргументы должны быть JSON-объектом"
            })

        try:

            return self.tools_map[name](**args)

        except Exception as e:

            return self.result({
                "error": str(e),
                "type": type(e).__name__
            })

    # ========================================================
    # HELPERS
    # ========================================================

    @staticmethod
    def result(data: dict) -> str:

        return json.dumps(
            data,
            ensure_ascii=False
        )

    def confirm(self, description: str) -> bool:

        if not self.safe_mode:
            return True

        print("\n🛡️ [Security]")
        print(description)

        answer = input(
            "Разрешить? [y/N]: "
        ).strip().lower()

        return answer in ("y", "yes", "да", "д")

    @staticmethod
    def is_forbidden(text: str) -> bool:

        for pattern in FORBIDDEN_PATTERNS:

            if re.search(
                pattern,
                text,
                re.IGNORECASE
            ):
                return True

        return False

    @staticmethod
    def safe_path(path: str) -> Path:

        return Path(path).expanduser().resolve()

    def validate_url(self, url: str):

        parsed = urllib.parse.urlparse(url)

        if parsed.scheme not in ("http", "https"):
            raise ValueError("Разрешены только HTTP и HTTPS")

        if not parsed.hostname:
            raise ValueError("Некорректный URL")

        host = parsed.hostname

        if host.lower() == "localhost":
            raise ValueError("Локальные адреса запрещены")

        try:

            addresses = socket.getaddrinfo(
                host,
                None,
                type=socket.SOCK_STREAM
            )

            for address in addresses:

                ip = ipaddress.ip_address(
                    address[4][0]
                )

                if not ip.is_global:
                    raise ValueError(
                        "Доступ к локальным и служебным IP запрещён"
                    )

        except socket.gaierror as e:

            raise ValueError(
                f"Не удалось разрешить DNS: {e}"
            )

    # ========================================================
    # SYSTEM INFO
    # ========================================================

    def get_system_info(self):

        total, used, free = shutil.disk_usage(
            Path.cwd()
        )

        info = {
            "os": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
            "python": platform.python_version(),
            "cwd": str(Path.cwd()),
            "disk_total_gb": round(total / 1024**3, 2),
            "disk_used_gb": round(used / 1024**3, 2),
            "disk_free_gb": round(free / 1024**3, 2),
        }

        return self.result(info)

    # ========================================================
    # FILE SYSTEM
    # ========================================================

    def list_dir(self, path="."):

        target = self.safe_path(path)

        if not target.is_dir():

            return self.result({
                "error": "Директория не найдена"
            })

        items = []

        for item in target.iterdir():

            items.append({
                "name": item.name,
                "type": "directory" if item.is_dir() else "file"
            })

            if len(items) >= 100:
                break

        return self.result({
            "path": str(target),
            "items": items
        })

    def search_files(self, pattern, root_dir="."):

        root = self.safe_path(root_dir)

        if not root.is_dir():
            return self.result({"error": "Папка не найдена"})

        matches = []

        for path in root.rglob(pattern):

            if ".venv" in path.parts:
                continue

            matches.append(str(path))

            if len(matches) >= MAX_SEARCH_RESULTS:
                break

        return self.result({
            "root": str(root),
            "matches": matches
        })

    def read_file(self, filepath):

        target = self.safe_path(filepath)

        if not target.is_file():
            return self.result({"error": "Файл не найден"})

        if target.stat().st_size > 5 * 1024 * 1024:
            return self.result({"error": "Файл слишком большой"})

        content = target.read_text(
            encoding="utf-8",
            errors="replace"
        )

        return self.result({
            "filepath": str(target),
            "content": content[:MAX_FILE_READ]
        })

    def write_file(self, filepath, content):

        target = self.safe_path(filepath)

        if target.exists():

            if not self.confirm(
                f"Перезаписать файл: {target}"
            ):
                return self.result({"error": "Отменено"})

        else:

            if not self.confirm(
                f"Создать файл: {target}"
            ):
                return self.result({"error": "Отменено"})

        target.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        target.write_text(
            content,
            encoding="utf-8"
        )

        return self.result({
            "status": "ok",
            "path": str(target)
        })

    def append_file(self, filepath, content):

        target = self.safe_path(filepath)

        if not target.is_file():
            return self.result({"error": "Файл не найден"})

        if not self.confirm(
            f"Изменить файл: {target}"
        ):
            return self.result({"error": "Отменено"})

        with target.open(
            "a",
            encoding="utf-8"
        ) as f:

            f.write(content)

        return self.result({
            "status": "appended",
            "path": str(target)
        })

    def delete_path(self, path):

        target = self.safe_path(path)

        if target == Path(target.anchor):
            return self.result({"error": "Удаление корня запрещено"})

        if target == Path.home():
            return self.result({"error": "Удаление домашней папки запрещено"})

        if not target.exists() and not target.is_symlink():
            return self.result({"error": "Путь не существует"})

        if not self.confirm(
            f"Удалить: {target}"
        ):
            return self.result({"error": "Отменено"})

        if target.is_symlink() or target.is_file():
            target.unlink()

        elif target.is_dir():
            shutil.rmtree(target)

        return self.result({
            "status": "deleted",
            "path": str(target)
        })

    # ========================================================
    # ZIP
    # ========================================================

    def manage_zip(self, action, source, destination):

        src = self.safe_path(source)
        dst = self.safe_path(destination)

        if action == "zip":

            if not src.exists():
                return self.result({"error": "Источник не найден"})

            if not self.confirm(f"Создать архив: {dst}"):
                return self.result({"error": "Отменено"})

            dst.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            with zipfile.ZipFile(
                dst,
                "w",
                zipfile.ZIP_DEFLATED
            ) as archive:

                if src.is_dir():

                    for file in src.rglob("*"):

                        if file.is_file() and ".venv" not in file.parts:

                            archive.write(
                                file,
                                file.relative_to(src)
                            )

                else:

                    archive.write(src, src.name)

            return self.result({
                "status": "zipped",
                "archive": str(dst)
            })

        elif action == "unzip":

            if not src.is_file():
                return self.result({"error": "Архив не найден"})

            if not self.confirm(f"Распаковать архив в: {dst}"):
                return self.result({"error": "Отменено"})

            dst.mkdir(
                parents=True,
                exist_ok=True
            )

            with zipfile.ZipFile(src, "r") as archive:

                for member in archive.infolist():

                    destination_path = (
                        dst / member.filename
                    ).resolve()

                    if not destination_path.is_relative_to(dst):
                        raise ValueError(
                            "Обнаружен небезопасный путь в архиве"
                        )

                archive.extractall(dst)

            return self.result({
                "status": "unzipped",
                "folder": str(dst)
            })

        return self.result({
            "error": "Неизвестное действие"
        })

    # ========================================================
    # WEB SEARCH
    # ========================================================

    def web_search(self, query):
        try:
            from ddgs import DDGS
        except ImportError:
            return self.result({
                "error": "Библиотека ddgs не установлена. Выполни install_package('ddgs')"
            })

        try:
            with DDGS() as ddgs:
                raw_results = list(ddgs.text(query, region="ru-ru", max_results=6))

            results = [
                {
                    "title": item.get("title", ""),
                    "link": item.get("href", ""),
                    "snippet": item.get("body", ""),
                }
                for item in raw_results
            ]

            return self.result({
                "query": query,
                "results": results
            })
        except Exception as e:
            return self.result({
                "error": f"Ошибка поиска: {e}"
            })

    # ========================================================
    # WEBPAGE PARSER
    # ========================================================

    def parse_webpage(self, url, css_selector=""):

        if not HAS_WEB:
            return self.result({
                "error": "Библиотеки requests и beautifulsoup4 отсутствуют"
            })

        self.validate_url(url)

        response = requests.get(
            url,
            headers=self.headers,
            timeout=15,
            allow_redirects=False
        )

        response.raise_for_status()

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        for tag in soup([
            "script",
            "style",
            "noscript",
            "svg",
            "header",
            "footer",
            "nav"
        ]):
            tag.decompose()

        title = (
            soup.title.get_text(strip=True)
            if soup.title else "Без заголовка"
        )

        if css_selector:

            blocks = soup.select(css_selector)

            text = "\n".join(
                block.get_text(
                    separator=" ",
                    strip=True
                )
                for block in blocks
            )

        else:

            text = soup.get_text(
                separator="\n",
                strip=True
            )

        links = []

        for link in soup.find_all("a", href=True)[:15]:

            links.append({
                "text": link.get_text(strip=True)[:60],
                "url": urllib.parse.urljoin(
                    url,
                    link["href"]
                )
            })

        return self.result({
            "url": url,
            "title": title,
            "text": text[:4500],
            "links": links
        })

    # ========================================================
    # DOWNLOAD
    # ========================================================

    def download_file(self, url, save_path):

        if not HAS_WEB:
            return self.result({
                "error": "Библиотека requests отсутствует"
            })

        self.validate_url(url)

        target = self.safe_path(save_path)

        if target.exists():
            return self.result({
                "error": "Файл уже существует"
            })

        if not self.confirm(
            f"Скачать файл в: {target}"
        ):
            return self.result({"error": "Отменено"})

        target.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        try:

            with requests.get(
                url,
                headers=self.headers,
                stream=True,
                timeout=30,
                allow_redirects=False
            ) as response:

                response.raise_for_status()

                size = 0

                with target.open("wb") as file:

                    for chunk in response.iter_content(8192):

                        if not chunk:
                            continue

                        size += len(chunk)

                        if size > MAX_DOWNLOAD_SIZE:
                            raise ValueError(
                                "Превышен лимит скачивания"
                            )

                        file.write(chunk)

        except Exception:
            target.unlink(missing_ok=True)
            raise

        return self.result({
            "status": "downloaded",
            "path": str(target),
            "size": size
        })

    # ========================================================
    # TERMINAL
    # ========================================================

    def run_command(self, command):

        if self.is_forbidden(command):

            return self.result({
                "error": "Команда заблокирована"
            })

        if not self.confirm(
            f"Выполнить команду:\n{command}"
        ):
            return self.result({"error": "Отменено"})

        if platform.system() == "Windows":

            shell = True

        else:

            shell = True

        result = subprocess.run(
            command,
            shell=shell,
            capture_output=True,
            timeout=30
        )

        encoding = (
            "cp866"
            if platform.system() == "Windows"
            else "utf-8"
        )

        return self.result({
            "returncode": result.returncode,
            "stdout": result.stdout.decode(
                encoding,
                errors="replace"
            )[:2500],
            "stderr": result.stderr.decode(
                encoding,
                errors="replace"
            )[:1000]
        })

    # ========================================================
    # PYTHON
    # ========================================================

    def run_python(self, code):

        if self.is_forbidden(code):

            return self.result({
                "error": "Обнаружен запрещённый паттерн"
            })

        if not self.confirm(
            "Выполнить Python-код:\n" + code[:500]
        ):
            return self.result({"error": "Отменено"})

        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30
        )

        return self.result({
            "returncode": result.returncode,
            "stdout": result.stdout[:2500],
            "stderr": result.stderr[:1000]
        })

    # ========================================================
    # PACKAGE INSTALLATION
    # ========================================================

    def install_package(self, package_name):

        if not re.fullmatch(
            r"[A-Za-z0-9_.-]+",
            package_name
        ):
            return self.result({
                "error": "Некорректное имя пакета"
            })

        if not self.confirm(
            f"Установить пакет: {package_name}"
        ):
            return self.result({"error": "Отменено"})

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                package_name
            ],
            capture_output=True,
            text=True,
            timeout=60
        )

        return self.result({
            "returncode": result.returncode,
            "stdout": result.stdout[-1000:],
            "stderr": result.stderr[-1000:]
        })
