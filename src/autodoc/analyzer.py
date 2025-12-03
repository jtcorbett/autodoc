"""Repository analysis and structure scanning."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import git


@dataclass
class FileInfo:
    """Information about a single file."""

    path: Path
    relative_path: str
    extension: str
    size: int
    content: Optional[str] = None


@dataclass
class ModuleInfo:
    """Information about a Python module (directory with __init__.py)."""

    name: str
    path: Path
    relative_path: str
    files: list[FileInfo] = field(default_factory=list)


@dataclass
class RepoInfo:
    """Information about the analyzed repository."""

    name: str
    path: Path
    files: list[FileInfo] = field(default_factory=list)
    modules: list[ModuleInfo] = field(default_factory=list)
    languages: set[str] = field(default_factory=set)
    has_pyproject: bool = False
    has_package_json: bool = False
    entry_points: list[str] = field(default_factory=list)


LANGUAGE_EXTENSIONS = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".jsx": "JavaScript (React)",
    ".tsx": "TypeScript (React)",
    ".java": "Java",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".c": "C",
    ".cpp": "C++",
    ".h": "C/C++ Header",
    ".cs": "C#",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".scala": "Scala",
    ".r": "R",
    ".sql": "SQL",
    ".sh": "Shell",
    ".bash": "Bash",
    ".zsh": "Zsh",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".json": "JSON",
    ".xml": "XML",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".md": "Markdown",
}

BINARY_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".svg",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".mp3",
    ".mp4",
    ".wav",
    ".avi",
    ".mov",
    ".pdf",
    ".zip",
    ".tar",
    ".gz",
    ".rar",
    ".7z",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".pyc",
    ".pyo",
    ".class",
    ".o",
    ".obj",
}

SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "env",
    ".env",
    "dist",
    "build",
    ".tox",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "eggs",
    "*.egg-info",
    ".eggs",
}


class RepoAnalyzer:
    """Analyzes repository structure and content."""

    def __init__(self, repo_path: Path):
        self.repo_path = repo_path.resolve()
        self.gitignore_patterns: list[str] = []
        self._load_gitignore()

    def _load_gitignore(self) -> None:
        """Load .gitignore patterns if present."""
        gitignore_path = self.repo_path / ".gitignore"
        if gitignore_path.exists():
            with open(gitignore_path) as f:
                self.gitignore_patterns = [
                    line.strip()
                    for line in f
                    if line.strip() and not line.startswith("#")
                ]

    def _should_skip(self, path: Path) -> bool:
        """Check if path should be skipped."""
        name = path.name

        # Skip hidden files/dirs (except specific ones we want)
        if name.startswith(".") and name not in {".github", ".gitlab"}:
            return True

        # Skip known directories
        if path.is_dir() and name in SKIP_DIRS:
            return True

        # Skip binary files
        if path.is_file() and path.suffix.lower() in BINARY_EXTENSIONS:
            return True

        # Check gitignore patterns (simple matching)
        rel_path = str(path.relative_to(self.repo_path))
        for pattern in self.gitignore_patterns:
            if pattern in rel_path or rel_path.endswith(pattern):
                return True

        return False

    def _read_file_content(self, path: Path, max_size: int = 100_000) -> Optional[str]:
        """Read file content if it's not too large."""
        try:
            if path.stat().st_size > max_size:
                return None
            with open(path, encoding="utf-8", errors="ignore") as f:
                return f.read()
        except (OSError, UnicodeDecodeError):
            return None

    def _detect_language(self, extension: str) -> Optional[str]:
        """Detect language from file extension."""
        return LANGUAGE_EXTENSIONS.get(extension.lower())

    def scan(self, include_content: bool = True) -> RepoInfo:
        """Scan the repository and return structured information."""
        repo_info = RepoInfo(
            name=self.repo_path.name,
            path=self.repo_path,
        )

        # Check for common project files
        repo_info.has_pyproject = (self.repo_path / "pyproject.toml").exists()
        repo_info.has_package_json = (self.repo_path / "package.json").exists()

        # Find entry points
        for entry_point in ["main.py", "__main__.py", "app.py", "index.py", "setup.py"]:
            if (self.repo_path / entry_point).exists():
                repo_info.entry_points.append(entry_point)

        # Track modules (directories with __init__.py)
        module_paths: dict[Path, ModuleInfo] = {}

        # Walk the repository
        for path in sorted(self.repo_path.rglob("*")):
            if self._should_skip(path):
                continue

            if path.is_file():
                rel_path = str(path.relative_to(self.repo_path))
                extension = path.suffix

                # Detect language
                lang = self._detect_language(extension)
                if lang:
                    repo_info.languages.add(lang)

                # Create file info
                file_info = FileInfo(
                    path=path,
                    relative_path=rel_path,
                    extension=extension,
                    size=path.stat().st_size,
                    content=self._read_file_content(path) if include_content else None,
                )

                repo_info.files.append(file_info)

                # Check if this file belongs to a Python module
                if extension == ".py":
                    parent = path.parent
                    if (parent / "__init__.py").exists() and parent != self.repo_path:
                        if parent not in module_paths:
                            module_paths[parent] = ModuleInfo(
                                name=parent.name,
                                path=parent,
                                relative_path=str(parent.relative_to(self.repo_path)),
                            )
                        module_paths[parent].files.append(file_info)

        repo_info.modules = list(module_paths.values())

        return repo_info

    def get_file_tree(self) -> str:
        """Generate a text representation of the file tree."""
        lines = [f"{self.repo_path.name}/"]

        def add_tree(path: Path, prefix: str = "") -> None:
            entries = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name))
            entries = [e for e in entries if not self._should_skip(e)]

            for i, entry in enumerate(entries):
                is_last = i == len(entries) - 1
                connector = "└── " if is_last else "├── "
                lines.append(f"{prefix}{connector}{entry.name}")

                if entry.is_dir():
                    extension = "    " if is_last else "│   "
                    add_tree(entry, prefix + extension)

        add_tree(self.repo_path)
        return "\n".join(lines)
