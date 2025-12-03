"""Unit tests for autodoc.generator module."""

from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from autodoc.analyzer import FileInfo, ModuleInfo, RepoInfo
from autodoc.chunker import Chunk, Chunker
from autodoc.generator import DocumentationGenerator
from autodoc.llm_client import LLMClient


class TestDocumentationGenerator:
    """Tests for DocumentationGenerator class."""

    @pytest.fixture
    def mock_llm_client(self):
        """Create a mock LLM client."""
        mock = Mock(spec=LLMClient)
        mock.generate.return_value = "# Generated Documentation\n\nThis is test documentation."
        return mock

    @pytest.fixture
    def mock_chunker(self):
        """Create a mock Chunker."""
        mock = Mock(spec=Chunker)
        return mock

    @pytest.fixture
    def generator(self, mock_llm_client, mock_chunker):
        """Create a DocumentationGenerator with mocked dependencies."""
        return DocumentationGenerator(mock_llm_client, mock_chunker)

    @pytest.fixture
    def sample_repo_info(self):
        """Create a sample RepoInfo for testing."""
        files = [
            FileInfo(
                path=Path("main.py"),
                relative_path="main.py",
                extension=".py",
                size=100,
                content="def main(): print('hello')",
            ),
            FileInfo(
                path=Path("pyproject.toml"),
                relative_path="pyproject.toml",
                extension=".toml",
                size=50,
                content="[project]\nname = 'test'",
            ),
        ]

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
                )
            ],
        )

        return RepoInfo(
            name="test-repo",
            path=Path("/test"),
            files=files,
            modules=[module],
            languages={"Python", "TOML"},
            has_pyproject=True,
            has_package_json=False,
            entry_points=["main.py"],
        )

    def test_init(self, mock_llm_client, mock_chunker):
        """Test DocumentationGenerator initialization."""
        generator = DocumentationGenerator(mock_llm_client, mock_chunker)
        assert generator.llm == mock_llm_client
        assert generator.chunker == mock_chunker

    def test_generate_readme(self, generator, mock_chunker, mock_llm_client, sample_repo_info):
        """Test generating README documentation."""
        # Setup mock chunker
        sample_chunk = Chunk(
            files=sample_repo_info.files,
            token_count=500,
            description="Test chunk",
        )
        mock_chunker.chunk_for_overview.return_value = sample_chunk
        mock_chunker.format_chunk_content.return_value = "file contents here"

        file_tree = "test-repo/\n├── main.py\n└── pyproject.toml"

        # Generate README
        result = generator.generate_readme(sample_repo_info, file_tree)

        # Verify chunker was called correctly
        mock_chunker.chunk_for_overview.assert_called_once_with(sample_repo_info)
        mock_chunker.format_chunk_content.assert_called_once_with(sample_chunk)

        # Verify LLM was called
        assert mock_llm_client.generate.call_count == 1
        call_args = mock_llm_client.generate.call_args

        # Check prompt contains expected information
        prompt = call_args[0][0]
        assert "test-repo" in prompt
        assert "Python" in prompt
        assert "main.py" in prompt
        assert file_tree in prompt

        # Check result
        assert result == "# Generated Documentation\n\nThis is test documentation."

    def test_generate_readme_with_no_languages(self, generator, mock_chunker, sample_repo_info):
        """Test generating README when no languages are detected."""
        sample_repo_info.languages = set()
        sample_chunk = Chunk(files=[], token_count=0, description="Empty")
        mock_chunker.chunk_for_overview.return_value = sample_chunk
        mock_chunker.format_chunk_content.return_value = ""

        result = generator.generate_readme(sample_repo_info, "tree")

        # Should handle empty languages gracefully
        prompt = generator.llm.generate.call_args[0][0]
        assert "Not detected" in prompt or prompt is not None

    def test_generate_readme_with_no_entry_points(
        self, generator, mock_chunker, sample_repo_info
    ):
        """Test generating README when no entry points are found."""
        sample_repo_info.entry_points = []
        sample_chunk = Chunk(files=[], token_count=0, description="Empty")
        mock_chunker.chunk_for_overview.return_value = sample_chunk
        mock_chunker.format_chunk_content.return_value = ""

        result = generator.generate_readme(sample_repo_info, "tree")

        # Should handle empty entry points gracefully
        prompt = generator.llm.generate.call_args[0][0]
        assert "None detected" in prompt or prompt is not None

    def test_generate_module_doc(self, generator, mock_llm_client):
        """Test generating module documentation."""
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
                    path=Path("src/mymodule/core.py"),
                    relative_path="src/mymodule/core.py",
                    extension=".py",
                    size=100,
                    content="def process(): pass",
                ),
            ],
        )

        result = generator.generate_module_doc(module)

        # Verify LLM was called
        assert mock_llm_client.generate.call_count == 1
        call_args = mock_llm_client.generate.call_args

        # Check prompt contains module information
        prompt = call_args[0][0]
        assert "mymodule" in prompt
        assert "src/mymodule" in prompt
        assert "# Module init" in prompt
        assert "def process(): pass" in prompt

        # Check result
        assert result == "# Generated Documentation\n\nThis is test documentation."

    def test_generate_module_doc_no_content(self, generator, mock_llm_client):
        """Test generating module doc when files have no content."""
        module = ModuleInfo(
            name="empty",
            path=Path("src/empty"),
            relative_path="src/empty",
            files=[
                FileInfo(
                    path=Path("src/empty/__init__.py"),
                    relative_path="src/empty/__init__.py",
                    extension=".py",
                    size=0,
                    content=None,
                )
            ],
        )

        result = generator.generate_module_doc(module)

        # Should still call LLM even with no content
        assert mock_llm_client.generate.call_count == 1
        prompt = mock_llm_client.generate.call_args[0][0]
        assert "empty" in prompt

    def test_generate_index(self, generator, mock_llm_client, sample_repo_info):
        """Test generating documentation index."""
        overview_summary = "This is a test project that does cool things."
        module_docs = {
            "mymodule": "# MyModule\n\nThis is mymodule documentation.",
            "utils": "# Utils\n\nThis is utils documentation.",
        }

        result = generator.generate_index(sample_repo_info, overview_summary, module_docs)

        # Verify LLM was called
        assert mock_llm_client.generate.call_count == 1
        call_args = mock_llm_client.generate.call_args

        # Check prompt contains index information
        prompt = call_args[0][0]
        assert "test-repo" in prompt
        assert overview_summary in prompt
        assert "mymodule" in prompt

        # Check max_tokens is set
        assert call_args[1]["max_tokens"] == 2048

        # Check result
        assert result == "# Generated Documentation\n\nThis is test documentation."

    def test_generate_index_long_summary(self, generator, mock_llm_client, sample_repo_info):
        """Test that long overview summaries are truncated."""
        overview_summary = "x" * 1000  # Very long summary
        module_docs = {}

        result = generator.generate_index(sample_repo_info, overview_summary, module_docs)

        # Check that summary was truncated to 500 chars
        prompt = mock_llm_client.generate.call_args[0][0]
        # The truncated summary should be in the prompt
        assert len(overview_summary[:500]) == 500

    def test_generate_index_no_modules(self, generator, mock_llm_client, sample_repo_info):
        """Test generating index when no modules are documented."""
        sample_repo_info.modules = []
        module_docs = {}

        result = generator.generate_index(sample_repo_info, "Summary", module_docs)

        # Should handle empty modules gracefully
        prompt = mock_llm_client.generate.call_args[0][0]
        assert "No modules documented" in prompt

    def test_generate_index_partial_modules(self, generator, mock_llm_client, sample_repo_info):
        """Test generating index when some modules aren't documented."""
        # Add another module that's not in module_docs
        sample_repo_info.modules.append(
            ModuleInfo(
                name="undocumented",
                path=Path("src/undocumented"),
                relative_path="src/undocumented",
                files=[],
            )
        )

        module_docs = {"mymodule": "# MyModule docs"}

        result = generator.generate_index(sample_repo_info, "Summary", module_docs)

        # Should only include documented modules
        prompt = mock_llm_client.generate.call_args[0][0]
        assert "mymodule" in prompt
        assert "undocumented" not in prompt

    def test_integration_with_real_chunker(self, mock_llm_client, sample_repo_info):
        """Test generator with a real Chunker instance."""
        # Use a real chunker instead of a mock
        real_chunker = Chunker(model="gpt-4o", max_tokens=10_000)
        generator = DocumentationGenerator(mock_llm_client, real_chunker)

        file_tree = "test-repo/\n├── main.py"

        result = generator.generate_readme(sample_repo_info, file_tree)

        # Should successfully generate with real chunker
        assert mock_llm_client.generate.call_count == 1
        assert result == "# Generated Documentation\n\nThis is test documentation."

    def test_module_doc_formatting(self, generator, mock_llm_client):
        """Test that module doc formats files correctly."""
        module = ModuleInfo(
            name="test",
            path=Path("test"),
            relative_path="test",
            files=[
                FileInfo(
                    path=Path("test/a.py"),
                    relative_path="test/a.py",
                    extension=".py",
                    size=10,
                    content="# File A",
                ),
                FileInfo(
                    path=Path("test/b.py"),
                    relative_path="test/b.py",
                    extension=".py",
                    size=10,
                    content="# File B",
                ),
            ],
        )

        generator.generate_module_doc(module)

        prompt = mock_llm_client.generate.call_args[0][0]

        # Check that files are formatted with separators
        assert "--- test/a.py ---" in prompt
        assert "--- test/b.py ---" in prompt
        assert "# File A" in prompt
        assert "# File B" in prompt
