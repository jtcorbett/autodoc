"""Prompt templates for documentation generation."""

SYSTEM_PROMPT = """You are an expert technical documentation writer. Your task is to analyze \
code repositories and generate clear, comprehensive documentation.

Guidelines:
- Be concise but thorough
- Use consistent Markdown formatting
- Include code examples where helpful
- Focus on explaining "why" not just "what"
- Identify and document design patterns
- Structure documentation for easy navigation
- Use proper headings and sections"""

README_PROMPT = """Analyze this repository and generate a comprehensive README.md file.

Repository name: {repo_name}
Detected languages: {languages}
Entry points: {entry_points}

File tree:
{file_tree}

Key files content:
{files_content}

Generate a README with these sections:
1. # Project Name - A clear title and one-line description
2. ## Overview - What this project does and why it exists (2-3 paragraphs)
3. ## Features - Key features as a bullet list
4. ## Project Structure - Brief explanation of directory layout
5. ## Installation - How to install/setup (based on detected package manager)
6. ## Usage - Basic usage examples
7. ## Documentation - Link to docs/ folder for detailed documentation

Important:
- Make the README welcoming and informative
- Include actual code examples if you can infer usage patterns
- Reference the docs/ folder for detailed module documentation
- Keep it focused and scannable"""

MODULE_PROMPT = """Generate detailed documentation for this module.

Module name: {module_name}
Module path: {module_path}

Files in this module:
{files_content}

Generate documentation with these sections:
1. # Module Name - Clear title
2. ## Overview - What this module does (1-2 paragraphs)
3. ## Key Components - List and describe main classes/functions
4. ## API Reference - Document public interfaces with parameters and return types
5. ## Usage Examples - Show how to use this module
6. ## Dependencies - What other modules this depends on (if apparent)

Important:
- Focus on public API, not internal implementation
- Include type hints in examples where applicable
- Be concise but complete"""

INDEX_PROMPT = """Generate an index page for the documentation.

Repository name: {repo_name}
Overview summary: {overview_summary}

Available module documentation:
{module_list}

Generate a docs/index.md with:
1. # Documentation - Title
2. ## Overview - Brief project summary
3. ## Modules - List of module docs with brief descriptions and links

Keep it brief - this is a navigation page."""
