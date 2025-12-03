"""CLI interface for autodoc."""

from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel

from autodoc.orchestrator import DocumentationOrchestrator

app = typer.Typer(
    name="autodoc",
    help="AI-powered automatic documentation generator for repositories.",
)
console = Console()


@app.command()
def generate(
    repo_path: Path = typer.Argument(
        ...,
        help="Path to the repository to document",
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
    ),
    output: Path = typer.Option(
        ...,
        "--output",
        "-o",
        help="Output directory for generated documentation",
    ),
    model: str = typer.Option(
        "gpt-4o",
        "--model",
        "-m",
        help="LLM model to use for generation",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Enable verbose output",
    ),
) -> None:
    """Generate documentation for a repository."""
    console.print(
        Panel(
            f"[bold blue]Autodoc[/bold blue]\n"
            f"Repository: {repo_path}\n"
            f"Output: {output}\n"
            f"Model: {model}",
            title="Documentation Generator",
        )
    )

    try:
        orchestrator = DocumentationOrchestrator(
            repo_path=repo_path,
            output_path=output,
            model=model,
            verbose=verbose,
        )

        result = orchestrator.generate()

        # Print summary
        console.print()
        if result.errors:
            console.print("[yellow]Completed with errors:[/yellow]")
            for error in result.errors:
                console.print(f"  [red]• {error}[/red]")
        else:
            console.print("[green]Documentation generated successfully![/green]")

        console.print()
        console.print(f"[bold]Output files:[/bold]")
        console.print(f"  • README: {result.readme_path}")
        console.print(f"  • Docs: {result.docs_path}")
        for doc in result.module_docs:
            console.print(f"    • {doc.name}")

    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        if verbose:
            console.print_exception()
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
