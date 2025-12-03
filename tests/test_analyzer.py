"""Unit tests for autodoc.analyzer module."""

import tempfile
from pathlib import Path

import pytest

from autodoc.analyzer import (
    LANGUAGE_EXTENSIONS,
    FileInfo,
    ModuleInfo,
    RepoAnalyzer,
    RepoInfo,
)


class TestRepoAnalyzer:
    """Tests for RepoAnalyzer class."""

    @pytest.fixture
    def temp_repo(self):
        """Create a temporary repository structure for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_path = Path(tmpdir)

            # Create a simple project structure
            (repo_path / "src").mkdir()
            (repo_path / "src" / "mypackage").mkdir()
            (repo_path / "src" / "mypackage" / "__init__.py").write_text(
                "# Package init"
            )
            (repo_path / "src" / "mypackage" / "core.py").write_text(
                "def hello(): return 'world'"
            )
            (repo_path / "main.py").write_text("print('hello')")
            (repo_path / "pyproject.toml").write_text("[project]\nname = 'test'")
            (repo_path / "README.md").write_text("# Test Project")

            # Create directories that should be skipped
            (repo_path / "__pycache__").mkdir()
            (repo_path / "__pycache__" / "test.pyc").write_text("binary")
            (repo_path / ".git").mkdir()
            (repo_path / ".git" / "config").write_text("git config")

            yield repo_path

    def test_init(self, temp_repo):
        """Test RepoAnalyzer initialization."""
        analyzer = RepoAnalyzer(temp_repo)
        assert analyzer.repo_path == temp_repo.resolve()
        assert isinstance(analyzer.gitignore_patterns, list)

    def test_load_gitignore(self, temp_repo):
        """Test loading .gitignore patterns."""
        gitignore_path = temp_repo / ".gitignore"
        gitignore_path.write_text("*.pyc\n__pycache__\n# comment\n\ndist/\n")

        analyzer = RepoAnalyzer(temp_repo)
        assert "*.pyc" in analyzer.gitignore_patterns
        assert "__pycache__" in analyzer.gitignore_patterns
        assert "dist/" in analyzer.gitignore_patterns
        assert "# comment" not in analyzer.gitignore_patterns
        assert "" not in analyzer.gitignore_patterns

    def test_should_skip_hidden_files(self, temp_repo):
        """Test skipping hidden files."""
        analyzer = RepoAnalyzer(temp_repo)
        # Create the directories/files so they can be checked
        # Use analyzer.repo_path to get the resolved path
        (analyzer.repo_path / ".hidden").mkdir()
        (analyzer.repo_path / ".github").mkdir()
        (analyzer.repo_path / "regular.py").touch()

        assert analyzer._should_skip(analyzer.repo_path / ".hidden")
        assert not analyzer._should_skip(analyzer.repo_path / ".github")
        assert not analyzer._should_skip(analyzer.repo_path / "regular.py")

    def test_should_skip_directories(self, temp_repo):
        """Test skipping known directories."""
        analyzer = RepoAnalyzer(temp_repo)
        # Create directories to test (use resolved path)
        # __pycache__ already exists from fixture
        (analyzer.repo_path / "node_modules").mkdir()
        # .git already exists from temp_repo fixture
        # src already exists from temp_repo fixture

        assert analyzer._should_skip(analyzer.repo_path / "__pycache__")
        assert analyzer._should_skip(analyzer.repo_path / "node_modules")
        assert analyzer._should_skip(analyzer.repo_path / ".git")
        assert not analyzer._should_skip(analyzer.repo_path / "src")

    def test_should_skip_binary_files(self, temp_repo):
        """Test skipping binary file extensions."""
        analyzer = RepoAnalyzer(temp_repo)
        (analyzer.repo_path / "image.png").touch()
        (analyzer.repo_path / "archive.zip").touch()
        (analyzer.repo_path / "script.py").touch()

        assert analyzer._should_skip(analyzer.repo_path / "image.png")
        assert analyzer._should_skip(analyzer.repo_path / "archive.zip")
        assert not analyzer._should_skip(analyzer.repo_path / "script.py")

    def test_detect_language(self, temp_repo):
        """Test language detection from file extensions."""
        analyzer = RepoAnalyzer(temp_repo)
        assert analyzer._detect_language(".py") == "Python"
        assert analyzer._detect_language(".js") == "JavaScript"
        assert analyzer._detect_language(".ts") == "TypeScript"
        assert analyzer._detect_language(".go") == "Go"
        assert analyzer._detect_language(".unknown") is None

    def test_read_file_content(self, temp_repo):
        """Test reading file content."""
        analyzer = RepoAnalyzer(temp_repo)
        test_file = temp_repo / "test.txt"
        test_content = "Hello, World!"
        test_file.write_text(test_content)

        content = analyzer._read_file_content(test_file)
        assert content == test_content

    def test_read_file_content_size_limit(self, temp_repo):
        """Test that large files return None."""
        analyzer = RepoAnalyzer(temp_repo)
        large_file = temp_repo / "large.txt"
        large_file.write_text("x" * 200_000)

        content = analyzer._read_file_content(large_file, max_size=100_000)
        assert content is None

    def test_scan_basic_structure(self, temp_repo):
        """Test scanning basic repository structure."""
        analyzer = RepoAnalyzer(temp_repo)
        repo_info = analyzer.scan(include_content=False)

        assert repo_info.name == temp_repo.name
        # Use resolve() to handle symlink differences on macOS
        assert repo_info.path.resolve() == temp_repo.resolve()
        assert repo_info.has_pyproject is True
        assert "main.py" in repo_info.entry_points

    def test_scan_detects_languages(self, temp_repo):
        """Test that scan detects programming languages."""
        analyzer = RepoAnalyzer(temp_repo)
        repo_info = analyzer.scan(include_content=False)

        assert "Python" in repo_info.languages
        assert "Markdown" in repo_info.languages

    def test_scan_finds_modules(self, temp_repo):
        """Test that scan identifies Python modules."""
        analyzer = RepoAnalyzer(temp_repo)
        repo_info = analyzer.scan(include_content=True)

        # Should find the mypackage module
        module_names = [m.name for m in repo_info.modules]
        assert "mypackage" in module_names

        # Check module details
        mypackage = next(m for m in repo_info.modules if m.name == "mypackage")
        assert mypackage.path.name == "mypackage"
        assert len(mypackage.files) >= 2  # __init__.py and core.py

    def test_scan_includes_content(self, temp_repo):
        """Test that scan includes file content when requested."""
        analyzer = RepoAnalyzer(temp_repo)
        repo_info = analyzer.scan(include_content=True)

        # Find main.py in files
        main_file = next(f for f in repo_info.files if f.relative_path == "main.py")
        assert main_file.content == "print('hello')"

    def test_scan_excludes_content(self, temp_repo):
        """Test that scan excludes file content when not requested."""
        analyzer = RepoAnalyzer(temp_repo)
        repo_info = analyzer.scan(include_content=False)

        for file in repo_info.files:
            assert file.content is None

    def test_get_file_tree(self, temp_repo):
        """Test generating file tree representation."""
        analyzer = RepoAnalyzer(temp_repo)
        tree = analyzer.get_file_tree()

        # Check that tree contains expected structure
        assert temp_repo.name in tree
        assert "src" in tree
        assert "main.py" in tree
        assert "pyproject.toml" in tree
        assert "README.md" in tree

        # Check that skipped directories don't appear
        assert "__pycache__" not in tree
        assert ".git" not in tree

    def test_file_info_dataclass(self):
        """Test FileInfo dataclass."""
        file_info = FileInfo(
            path=Path("/test/file.py"),
            relative_path="file.py",
            extension=".py",
            size=1024,
            content="def test(): pass",
        )

        assert file_info.path == Path("/test/file.py")
        assert file_info.relative_path == "file.py"
        assert file_info.extension == ".py"
        assert file_info.size == 1024
        assert file_info.content == "def test(): pass"

    def test_module_info_dataclass(self):
        """Test ModuleInfo dataclass."""
        module_info = ModuleInfo(
            name="mymodule",
            path=Path("/test/mymodule"),
            relative_path="src/mymodule",
            files=[],
        )

        assert module_info.name == "mymodule"
        assert module_info.path == Path("/test/mymodule")
        assert module_info.relative_path == "src/mymodule"
        assert module_info.files == []

    def test_repo_info_dataclass(self):
        """Test RepoInfo dataclass."""
        repo_info = RepoInfo(
            name="test-repo",
            path=Path("/test"),
            files=[],
            modules=[],
            languages={"Python", "JavaScript"},
            has_pyproject=True,
            has_package_json=False,
            entry_points=["main.py"],
        )

        assert repo_info.name == "test-repo"
        assert repo_info.path == Path("/test")
        assert "Python" in repo_info.languages
        assert "JavaScript" in repo_info.languages
        assert repo_info.has_pyproject is True
        assert repo_info.has_package_json is False
        assert "main.py" in repo_info.entry_points

    def test_language_extensions_map(self):
        """Test that LANGUAGE_EXTENSIONS map is properly defined."""
        assert ".py" in LANGUAGE_EXTENSIONS
        assert LANGUAGE_EXTENSIONS[".py"] == "Python"
        assert ".js" in LANGUAGE_EXTENSIONS
        assert ".ts" in LANGUAGE_EXTENSIONS
        assert ".go" in LANGUAGE_EXTENSIONS
        assert ".rs" in LANGUAGE_EXTENSIONS
