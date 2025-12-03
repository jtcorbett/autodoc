"""Code chunking for LLM context limits."""

from dataclasses import dataclass

import tiktoken

from autodoc.analyzer import FileInfo, RepoInfo


@dataclass
class Chunk:
    """A chunk of code that fits within LLM context limits."""

    files: list[FileInfo]
    token_count: int
    description: str


class Chunker:
    """Splits repository content into LLM-processable chunks."""

    def __init__(self, model: str = "gpt-4o", max_tokens: int = 100_000):
        self.model = model
        self.max_tokens = max_tokens
        # Use cl100k_base encoding (used by GPT-4 and GPT-4o)
        try:
            self.encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            self.encoding = tiktoken.get_encoding("cl100k_base")

    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.encoding.encode(text))

    def _file_priority(self, file: FileInfo) -> int:
        """Assign priority to files (lower = higher priority)."""
        name = file.path.name.lower()
        rel = file.relative_path.lower()

        # Entry points are highest priority
        if name in {"main.py", "__main__.py", "app.py", "index.py", "index.ts", "index.js"}:
            return 0

        # Config files
        if name in {"pyproject.toml", "package.json", "setup.py", "cargo.toml"}:
            return 1

        # README and docs
        if name.startswith("readme") or name == "contributing.md":
            return 2

        # __init__.py files (module definitions)
        if name == "__init__.py":
            return 3

        # Source files in src/ directory
        if rel.startswith("src/"):
            return 4

        # Test files
        if "test" in rel or name.startswith("test_"):
            return 8

        # Other source files
        if file.extension in {".py", ".js", ".ts", ".go", ".rs", ".java"}:
            return 5

        # Config and other files
        return 6

    def chunk_for_overview(self, repo_info: RepoInfo) -> Chunk:
        """Create a chunk suitable for generating the overview/README."""
        # For overview, we want:
        # 1. File tree structure
        # 2. Entry points and config files
        # 3. As many important files as fit

        files_with_content = [f for f in repo_info.files if f.content]
        sorted_files = sorted(files_with_content, key=self._file_priority)

        selected_files: list[FileInfo] = []
        total_tokens = 0

        # Reserve tokens for prompts and file tree
        reserved_tokens = 10_000

        for file in sorted_files:
            if file.content:
                file_tokens = self.count_tokens(file.content)
                # Include file path in token count
                file_tokens += self.count_tokens(f"\n--- {file.relative_path} ---\n")

                if total_tokens + file_tokens < self.max_tokens - reserved_tokens:
                    selected_files.append(file)
                    total_tokens += file_tokens

        return Chunk(
            files=selected_files,
            token_count=total_tokens,
            description="Overview chunk with prioritized files",
        )

    def chunk_for_modules(self, repo_info: RepoInfo) -> list[Chunk]:
        """Create chunks for each module's documentation."""
        chunks = []

        for module in repo_info.modules:
            module_files = [f for f in module.files if f.content]
            if not module_files:
                continue

            total_tokens = 0
            for file in module_files:
                if file.content:
                    total_tokens += self.count_tokens(file.content)
                    total_tokens += self.count_tokens(f"\n--- {file.relative_path} ---\n")

            chunks.append(
                Chunk(
                    files=module_files,
                    token_count=total_tokens,
                    description=f"Module: {module.name}",
                )
            )

        return chunks

    def format_chunk_content(self, chunk: Chunk) -> str:
        """Format chunk files into a single string for LLM."""
        parts = []
        for file in chunk.files:
            if file.content:
                parts.append(f"\n--- {file.relative_path} ---\n{file.content}")
        return "\n".join(parts)
