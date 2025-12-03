"""Documentation generation using LLM."""

from autodoc.analyzer import ModuleInfo, RepoInfo
from autodoc.chunker import Chunk, Chunker
from autodoc.llm_client import LLMClient
from autodoc.prompts import INDEX_PROMPT, MODULE_PROMPT, README_PROMPT, SYSTEM_PROMPT


class DocumentationGenerator:
    """Generates documentation using LLM."""

    def __init__(self, llm_client: LLMClient, chunker: Chunker):
        self.llm = llm_client
        self.chunker = chunker

    def generate_readme(self, repo_info: RepoInfo, file_tree: str) -> str:
        """Generate the top-level README."""
        # Get prioritized chunk for overview
        chunk = self.chunker.chunk_for_overview(repo_info)
        files_content = self.chunker.format_chunk_content(chunk)

        prompt = README_PROMPT.format(
            repo_name=repo_info.name,
            languages=", ".join(sorted(repo_info.languages)) or "Not detected",
            entry_points=", ".join(repo_info.entry_points) or "None detected",
            file_tree=file_tree,
            files_content=files_content,
        )

        return self.llm.generate(prompt, system_prompt=SYSTEM_PROMPT)

    def generate_module_doc(self, module: ModuleInfo) -> str:
        """Generate documentation for a single module."""
        files_content = []
        for file in module.files:
            if file.content:
                files_content.append(f"\n--- {file.relative_path} ---\n{file.content}")

        prompt = MODULE_PROMPT.format(
            module_name=module.name,
            module_path=module.relative_path,
            files_content="\n".join(files_content),
        )

        return self.llm.generate(prompt, system_prompt=SYSTEM_PROMPT)

    def generate_index(
        self, repo_info: RepoInfo, overview_summary: str, module_docs: dict[str, str]
    ) -> str:
        """Generate the documentation index."""
        module_list = []
        for module in repo_info.modules:
            if module.name in module_docs:
                module_list.append(f"- [{module.name}](modules/{module.name}.md)")

        prompt = INDEX_PROMPT.format(
            repo_name=repo_info.name,
            overview_summary=overview_summary[:500],  # Truncate for prompt
            module_list="\n".join(module_list) if module_list else "No modules documented",
        )

        return self.llm.generate(prompt, system_prompt=SYSTEM_PROMPT, max_tokens=2048)
