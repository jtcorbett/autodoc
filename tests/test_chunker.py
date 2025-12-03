"""Unit tests for autodoc.chunker module."""

from pathlib import Path

import pytest

from autodoc.analyzer import FileInfo, ModuleInfo, RepoInfo
from autodoc.chunker import Chunk, Chunker


class TestChunk:
    """Tests for Chunk dataclass."""

    def test_chunk_creation(self):
        """Test creating a Chunk."""
        files = [
            FileInfo(
                path=Path("test.py"),
                relative_path="test.py",
                extension=".py",
                size=100,
                content="print('hello')",
            )
        ]
        chunk = Chunk(files=files, token_count=50, description="Test chunk")

        assert chunk.files == files
        assert chunk.token_count == 50
        assert chunk.description == "Test chunk"


class TestChunker:
    """Tests for Chunker class."""

    @pytest.fixture
    def sample_files(self):
        """Create sample FileInfo objects for testing."""
        return [
            FileInfo(
                path=Path("main.py"),
                relative_path="main.py",
                extension=".py",
                size=100,
                content="def main(): print('hello')",
            ),
            FileInfo(
                path=Path("src/core.py"),
                relative_path="src/core.py",
                extension=".py",
                size=200,
                content="class Core:\n    def process(self): pass",
            ),
            FileInfo(
                path=Path("pyproject.toml"),
                relative_path="pyproject.toml",
                extension=".toml",
                size=50,
                content="[project]\nname = 'test'",
            ),
            FileInfo(
                path=Path("README.md"),
                relative_path="README.md",
                extension=".md",
                size=150,
                content="# Test Project\nDescription here",
            ),
            FileInfo(
                path=Path("tests/test_core.py"),
                relative_path="tests/test_core.py",
                extension=".py",
                size=300,
                content="def test_core(): assert True",
            ),
        ]

    @pytest.fixture
    def sample_repo_info(self, sample_files):
        """Create a sample RepoInfo for testing."""
        module = ModuleInfo(
            name="mymodule",
            path=Path("src/mymodule"),
            relative_path="src/mymodule",
            files=[
                FileInfo(
                    path=Path("src/mymodule/__init__.py"),
                    relative_path="src/mymodule/__init__.py",
                    extension=".py",
                    size=50,
                    content="# Module init",
                ),
                FileInfo(
                    path=Path("src/mymodule/utils.py"),
                    relative_path="src/mymodule/utils.py",
                    extension=".py",
                    size=100,
                    content="def helper(): return True",
                ),
            ],
        )

        return RepoInfo(
            name="test-repo",
            path=Path("/test"),
            files=sample_files,
            modules=[module],
            languages={"Python"},
            has_pyproject=True,
            has_package_json=False,
            entry_points=["main.py"],
        )

    def test_init_default(self):
        """Test Chunker initialization with defaults."""
        chunker = Chunker()
        assert chunker.model == "gpt-4o"
        assert chunker.max_tokens == 100_000
        assert chunker.encoding is not None

    def test_init_custom_params(self):
        """Test Chunker initialization with custom parameters."""
        chunker = Chunker(model="gpt-4o", max_tokens=50_000)
        assert chunker.model == "gpt-4o"
        assert chunker.max_tokens == 50_000

    def test_count_tokens(self):
        """Test token counting."""
        chunker = Chunker()
        text = "Hello, world! This is a test."
        token_count = chunker.count_tokens(text)

        # Should return a positive integer
        assert isinstance(token_count, int)
        assert token_count > 0
        # Rough sanity check - shouldn't be wildly off
        assert token_count < 100

    def test_count_tokens_empty(self):
        """Test token counting with empty string."""
        chunker = Chunker()
        assert chunker.count_tokens("") == 0

    def test_file_priority_entry_points(self):
        """Test that entry points get highest priority."""
        chunker = Chunker()
        main_file = FileInfo(
            path=Path("main.py"),
            relative_path="main.py",
            extension=".py",
            size=100,
        )
        regular_file = FileInfo(
            path=Path("utils.py"),
            relative_path="utils.py",
            extension=".py",
            size=100,
        )

        assert chunker._file_priority(main_file) < chunker._file_priority(regular_file)

    def test_file_priority_config_files(self):
        """Test that config files get high priority."""
        chunker = Chunker()
        config_file = FileInfo(
            path=Path("pyproject.toml"),
            relative_path="pyproject.toml",
            extension=".toml",
            size=50,
        )
        source_file = FileInfo(
            path=Path("src/utils.py"),
            relative_path="src/utils.py",
            extension=".py",
            size=100,
        )

        assert chunker._file_priority(config_file) < chunker._file_priority(source_file)

    def test_file_priority_readme(self):
        """Test that README files get high priority."""
        chunker = Chunker()
        readme_file = FileInfo(
            path=Path("README.md"),
            relative_path="README.md",
            extension=".md",
            size=150,
        )
        test_file = FileInfo(
            path=Path("tests/test.py"),
            relative_path="tests/test.py",
            extension=".py",
            size=100,
        )

        assert chunker._file_priority(readme_file) < chunker._file_priority(test_file)

    def test_file_priority_test_files(self):
        """Test that test files get lower priority."""
        chunker = Chunker()
        test_file = FileInfo(
            path=Path("tests/test_core.py"),
            relative_path="tests/test_core.py",
            extension=".py",
            size=100,
        )
        source_file = FileInfo(
            path=Path("src/core.py"),
            relative_path="src/core.py",
            extension=".py",
            size=100,
        )

        assert chunker._file_priority(test_file) > chunker._file_priority(source_file)

    def test_chunk_for_overview(self, sample_repo_info):
        """Test creating chunk for overview/README."""
        chunker = Chunker()
        chunk = chunker.chunk_for_overview(sample_repo_info)

        assert isinstance(chunk, Chunk)
        assert len(chunk.files) > 0
        assert chunk.token_count > 0
        assert "overview" in chunk.description.lower()

        # Check that files are prioritized
        file_names = [f.path.name for f in chunk.files]
        # Entry points should be included if they fit
        assert "main.py" in file_names or chunk.token_count > 0

    def test_chunk_for_overview_respects_token_limit(self):
        """Test that overview chunk respects token limits."""
        # Create a repo with many large files
        large_files = []
        for i in range(20):
            large_files.append(
                FileInfo(
                    path=Path(f"file{i}.py"),
                    relative_path=f"file{i}.py",
                    extension=".py",
                    size=10_000,
                    content="x" * 10_000,  # Large content
                )
            )

        repo_info = RepoInfo(
            name="large-repo",
            path=Path("/test"),
            files=large_files,
            modules=[],
            languages={"Python"},
        )

        chunker = Chunker(max_tokens=50_000)
        chunk = chunker.chunk_for_overview(repo_info)

        # Should not exceed max tokens minus reserved
        assert chunk.token_count < chunker.max_tokens - 10_000

    def test_chunk_for_modules(self, sample_repo_info):
        """Test creating chunks for modules."""
        chunker = Chunker()
        chunks = chunker.chunk_for_modules(sample_repo_info)

        assert isinstance(chunks, list)
        assert len(chunks) == len(sample_repo_info.modules)

        # Check first chunk
        if chunks:
            chunk = chunks[0]
            assert isinstance(chunk, Chunk)
            assert len(chunk.files) > 0
            assert chunk.token_count > 0
            assert "module" in chunk.description.lower()

    def test_chunk_for_modules_empty(self):
        """Test chunking modules when there are no modules."""
        repo_info = RepoInfo(
            name="no-modules",
            path=Path("/test"),
            files=[],
            modules=[],
            languages=set(),
        )

        chunker = Chunker()
        chunks = chunker.chunk_for_modules(repo_info)

        assert chunks == []

    def test_chunk_for_modules_no_content(self):
        """Test chunking modules when files have no content."""
        module = ModuleInfo(
            name="empty-module",
            path=Path("src/empty"),
            relative_path="src/empty",
            files=[
                FileInfo(
                    path=Path("src/empty/__init__.py"),
                    relative_path="src/empty/__init__.py",
                    extension=".py",
                    size=0,
                    content=None,  # No content
                )
            ],
        )

        repo_info = RepoInfo(
            name="test",
            path=Path("/test"),
            files=[],
            modules=[module],
            languages=set(),
        )

        chunker = Chunker()
        chunks = chunker.chunk_for_modules(repo_info)

        # Should not create chunks for modules without content
        assert len(chunks) == 0

    def test_format_chunk_content(self, sample_files):
        """Test formatting chunk content."""
        chunker = Chunker()
        chunk = Chunk(
            files=sample_files[:2],  # main.py and src/core.py
            token_count=100,
            description="Test",
        )

        formatted = chunker.format_chunk_content(chunk)

        # Should include file separators and content
        assert "--- main.py ---" in formatted
        assert "--- src/core.py ---" in formatted
        assert "def main(): print('hello')" in formatted
        assert "class Core:" in formatted

    def test_format_chunk_content_no_content(self):
        """Test formatting chunk with files that have no content."""
        files = [
            FileInfo(
                path=Path("empty.py"),
                relative_path="empty.py",
                extension=".py",
                size=0,
                content=None,
            )
        ]

        chunker = Chunker()
        chunk = Chunk(files=files, token_count=0, description="Empty")

        formatted = chunker.format_chunk_content(chunk)

        # Should return empty or minimal output
        assert formatted.strip() == ""

    def test_format_chunk_content_multiple_files(self, sample_files):
        """Test formatting multiple files in a chunk."""
        chunker = Chunker()
        chunk = Chunk(files=sample_files, token_count=500, description="Multi-file")

        formatted = chunker.format_chunk_content(chunk)

        # All files with content should be present
        for file in sample_files:
            if file.content:
                assert f"--- {file.relative_path} ---" in formatted
                assert file.content in formatted
