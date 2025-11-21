"""Generate API reference pages for mkdocstrings.

This script is executed by mkdocs-gen-files during the build process.
It creates virtual documentation pages that mkdocstrings populates
with auto-generated content from Python docstrings.
"""

from pathlib import Path

import mkdocs_gen_files

# Navigation structure for the generated reference
nav = mkdocs_gen_files.Nav()

# Modules to document
MODULES = {
    "api": {
        "path": Path("../api/app"),
        "sections": {
            "routers": ["repos", "search", "benchmarks", "jobs", "health"],
            "models": ["repos", "search", "benchmarks", "jobs"],
            "services": ["database", "qdrant", "temporal", "embeddings"],
        },
    },
    "workers": {
        "path": Path("../workers"),
        "sections": {
            "workflows": [
                "onboard_repo",
                "full_ingestion",
                "extract_benchmarks",
                "evaluate_agent",
            ],
            "activities": [
                "git_activities",
                "github_activities",
                "embedding_activities",
                "qdrant_activities",
                "lakefs_activities",
                "db_activities",
                "benchmark_activities",
                "sandbox_activities",
            ],
        },
    },
    "cli": {
        "path": Path("../cli/chronoforge_cli"),
        "sections": {
            "commands": ["repos", "benchmarks", "jobs", "search"],
        },
    },
}


def generate_module_page(module_path: str, output_path: str, title: str) -> None:
    """Generate a documentation page for a Python module.

    Args:
        module_path: Dotted Python module path (e.g., 'app.routers.repos')
        output_path: Output file path relative to docs
        title: Page title
    """
    with mkdocs_gen_files.open(output_path, "w") as f:
        f.write(f"# {title}\n\n")
        f.write(f"::: {module_path}\n")
        f.write("    options:\n")
        f.write("      show_root_heading: true\n")
        f.write("      show_source: true\n")
        f.write("      members_order: source\n")


def main() -> None:
    """Generate all reference documentation pages."""
    # Generate SUMMARY.md for literate-nav
    summary_lines = ["# Reference\n"]

    for project, config in MODULES.items():
        base_path = config["path"]

        for section, modules in config["sections"].items():
            summary_lines.append(f"\n## {section.title()}\n")

            for module_name in modules:
                # Construct Python module path
                if project == "api":
                    py_module = f"app.{section}.{module_name}"
                elif project == "workers":
                    py_module = f"{section}.{module_name}"
                elif project == "cli":
                    py_module = f"chronoforge_cli.{section}.{module_name}"
                else:
                    continue

                # Output path
                doc_path = f"reference/{project}/{section}/{module_name}.md"

                # Title
                title = module_name.replace("_", " ").title()

                # Check if source file exists
                if project == "api":
                    src_file = base_path / section / f"{module_name}.py"
                elif project == "workers":
                    src_file = base_path / section / f"{module_name}.py"
                elif project == "cli":
                    src_file = base_path / section / f"{module_name}.py"

                if src_file.exists():
                    generate_module_page(py_module, doc_path, title)
                    summary_lines.append(f"- [{title}]({doc_path})\n")

    # Write navigation summary
    with mkdocs_gen_files.open("reference/SUMMARY.md", "w") as nav_file:
        nav_file.writelines(summary_lines)


if __name__ == "__main__":
    main()
