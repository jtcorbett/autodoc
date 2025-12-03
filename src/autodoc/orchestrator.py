"""Main orchestration for documentation generation."""

from dataclasses import dataclass, field
from pathlib import Path

from rich.console import Console
from rich.status import Status

from autodoc.analyzer import RepoAnalyzer
from autodoc.chunker import Chunker
from autodoc.generator import DocumentationGenerator
from autodoc.llm_client import LLMClient


@dataclass
class GenerationResult:
    """Result of documentation generation."""

    readme_path: Path
    docs_path: Path
    module_docs: list[Path] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class DocumentationOrchestrator:
    """Coordinates the documentation generation process."""

    def __init__(
        self,
        repo_path: Path,
        output_path: Path,
        model: str = "gpt-4o",
        verbose: bool = False,
    ):
        self.repo_path = repo_path.resolve()
        self.output_path = output_path.resolve()
        self.model = model
        self.verbose = verbose
        self.console = Console()

    def _ensure_output_dirs(self) -> None:
        """Create output directory structure."""
        self.output_path.mkdir(parents=True, exist_ok=True)
        (self.output_path / "docs" / "modules").mkdir(parents=True, exist_ok=True)

    def generate(self) -> GenerationResult:
        """Run the full documentation generation process."""
        result = GenerationResult(
            readme_path=self.output_path / "README.md",
            docs_path=self.output_path / "docs",
        )

        self._ensure_output_dirs()

        # Step 1: Analyze repository
        with Status("Analyzing repository...", console=self.console):
            analyzer = RepoAnalyzer(self.repo_path)
            repo_info = analyzer.scan(include_content=True)
            file_tree = analyzer.get_file_tree()
        self.console.print("[green]✓[/green] Analyzed repository")

        if self.verbose:
            self.console.print(f"  Found {len(repo_info.files)} files")
            self.console.print(f"  Found {len(repo_info.modules)} modules")
            self.console.print(f"  Languages: {', '.join(repo_info.languages)}")

        # Step 2: Initialize LLM and generator
        with Status("Initializing LLM client...", console=self.console):
            llm_client = LLMClient(model=self.model)
            chunker = Chunker(model=self.model)
            generator = DocumentationGenerator(llm_client, chunker)
        self.console.print("[green]✓[/green] Initialized LLM client")

        # Step 3: Generate README
        with Status("Generating README...", console=self.console):
            try:
                readme_content = generator.generate_readme(repo_info, file_tree)
                with open(result.readme_path, "w") as f:
                    f.write(readme_content)
            except Exception as e:
                result.errors.append(f"README generation failed: {e}")
                readme_content = ""
        self.console.print("[green]✓[/green] Generated README")

        # Step 4: Generate module documentation
        module_docs: dict[str, str] = {}
        for module in repo_info.modules:
            with Status(f"Documenting {module.name}...", console=self.console):
                try:
                    doc_content = generator.generate_module_doc(module)
                    module_docs[module.name] = doc_content

                    doc_path = self.output_path / "docs" / "modules" / f"{module.name}.md"
                    with open(doc_path, "w") as f:
                        f.write(doc_content)
                    result.module_docs.append(doc_path)
                except Exception as e:
                    result.errors.append(f"Module {module.name} failed: {e}")
            self.console.print(f"[green]✓[/green] Documented {module.name}")

        # Step 5: Generate index
        with Status("Generating documentation index...", console=self.console):
            try:
                # Extract a summary from README for the index
                overview_summary = readme_content[:500] if readme_content else ""
                index_content = generator.generate_index(
                    repo_info, overview_summary, module_docs
                )
                index_path = self.output_path / "docs" / "index.md"
                with open(index_path, "w") as f:
                    f.write(index_content)
            except Exception as e:
                result.errors.append(f"Index generation failed: {e}")
        self.console.print("[green]✓[/green] Generated documentation index")

        return result
