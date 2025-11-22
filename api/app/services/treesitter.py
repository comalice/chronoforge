"""Tree-sitter service for code parsing and symbol extraction."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tree_sitter_languages import get_parser, get_language


# File extension to language mapping
LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cc": "cpp",
    ".rb": "ruby",
}


@dataclass
class Symbol:
    """Represents a code symbol (function, class, method, etc.)."""

    name: str
    qualified_name: str
    kind: str  # function, method, class, const
    start_line: int
    end_line: int
    signature: str | None = None
    children: list["Symbol"] = field(default_factory=list)


@dataclass
class CallSite:
    """Represents a function call within code."""

    name: str
    line: int


@dataclass
class Import:
    """Represents an import statement."""

    module: str
    line: int
    symbols: list[str] | None = None


class TreeSitterService:
    """Service for parsing code with tree-sitter."""

    def __init__(self):
        self._parsers: dict[str, Any] = {}

    def get_language_for_file(self, file_path: str) -> str | None:
        """Get language name for a file path."""
        ext = Path(file_path).suffix.lower()
        return LANGUAGE_MAP.get(ext)

    def get_parser(self, language: str) -> Any:
        """Get or create parser for a language."""
        if language not in self._parsers:
            self._parsers[language] = get_parser(language)
        return self._parsers[language]

    def parse(self, content: str, language: str) -> Any:
        """Parse code and return AST."""
        parser = self.get_parser(language)
        return parser.parse(content.encode())

    def extract_symbols(self, content: str, language: str) -> list[Symbol]:
        """Extract all symbol definitions from code."""
        tree = self.parse(content, language)
        symbols = []

        if language == "python":
            symbols = self._extract_python_symbols(tree.root_node, content)
        elif language in ("javascript", "typescript"):
            symbols = self._extract_js_symbols(tree.root_node, content)
        elif language == "go":
            symbols = self._extract_go_symbols(tree.root_node, content)
        elif language == "rust":
            symbols = self._extract_rust_symbols(tree.root_node, content)
        elif language == "java":
            symbols = self._extract_java_symbols(tree.root_node, content)
        else:
            # Fallback: try to find common patterns
            symbols = self._extract_generic_symbols(tree.root_node, content)

        return symbols

    def extract_calls(self, content: str, language: str, line_range: tuple[int, int]) -> list[CallSite]:
        """Extract function calls within a line range."""
        tree = self.parse(content, language)
        calls = []
        start_line, end_line = line_range

        def walk(node):
            # Check if node is a call expression
            if node.type in ("call", "call_expression", "function_call"):
                line = node.start_point[0] + 1
                if start_line <= line <= end_line:
                    # Try to get function name
                    name = self._get_call_name(node, content)
                    if name:
                        calls.append(CallSite(name=name, line=line))

            for child in node.children:
                walk(child)

        walk(tree.root_node)
        return calls

    def extract_imports(self, content: str, language: str) -> list[Import]:
        """Extract import statements."""
        tree = self.parse(content, language)
        imports = []

        if language == "python":
            imports = self._extract_python_imports(tree.root_node, content)
        elif language in ("javascript", "typescript"):
            imports = self._extract_js_imports(tree.root_node, content)
        elif language == "go":
            imports = self._extract_go_imports(tree.root_node, content)
        elif language == "rust":
            imports = self._extract_rust_imports(tree.root_node, content)

        return imports

    # --- Python extraction ---

    def _extract_python_symbols(self, root, content: str, prefix: str = "") -> list[Symbol]:
        """Extract symbols from Python code."""
        symbols = []
        lines = content.split("\n")

        for node in root.children:
            if node.type == "function_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = self._node_text(name_node, content)
                    qualified = f"{prefix}{name}" if prefix else name
                    params_node = node.child_by_field_name("parameters")
                    params = self._node_text(params_node, content) if params_node else "()"
                    return_node = node.child_by_field_name("return_type")
                    return_type = f" -> {self._node_text(return_node, content)}" if return_node else ""

                    symbols.append(Symbol(
                        name=name,
                        qualified_name=qualified,
                        kind="function",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"def {name}{params}{return_type}",
                    ))

            elif node.type == "class_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = self._node_text(name_node, content)
                    qualified = f"{prefix}{name}" if prefix else name
                    class_symbol = Symbol(
                        name=name,
                        qualified_name=qualified,
                        kind="class",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"class {name}",
                    )

                    # Extract methods
                    body = node.child_by_field_name("body")
                    if body:
                        for child in body.children:
                            if child.type == "function_definition":
                                method_name_node = child.child_by_field_name("name")
                                if method_name_node:
                                    method_name = self._node_text(method_name_node, content)
                                    params_node = child.child_by_field_name("parameters")
                                    params = self._node_text(params_node, content) if params_node else "()"
                                    class_symbol.children.append(Symbol(
                                        name=method_name,
                                        qualified_name=f"{qualified}.{method_name}",
                                        kind="method",
                                        start_line=child.start_point[0] + 1,
                                        end_line=child.end_point[0] + 1,
                                        signature=f"def {method_name}{params}",
                                    ))

                    symbols.append(class_symbol)

        return symbols

    def _extract_python_imports(self, root, content: str) -> list[Import]:
        """Extract Python imports."""
        imports = []

        for node in root.children:
            if node.type == "import_statement":
                # import foo, bar
                for child in node.children:
                    if child.type == "dotted_name":
                        imports.append(Import(
                            module=self._node_text(child, content),
                            line=node.start_point[0] + 1,
                        ))
            elif node.type == "import_from_statement":
                # from foo import bar, baz
                module_node = node.child_by_field_name("module_name")
                module = self._node_text(module_node, content) if module_node else ""

                imported_symbols = []
                for child in node.children:
                    if child.type == "dotted_name" and child != module_node:
                        imported_symbols.append(self._node_text(child, content))
                    elif child.type == "aliased_import":
                        name_node = child.child_by_field_name("name")
                        if name_node:
                            imported_symbols.append(self._node_text(name_node, content))

                imports.append(Import(
                    module=module,
                    line=node.start_point[0] + 1,
                    symbols=imported_symbols if imported_symbols else None,
                ))

        return imports

    # --- JavaScript/TypeScript extraction ---

    def _extract_js_symbols(self, root, content: str, prefix: str = "") -> list[Symbol]:
        """Extract symbols from JavaScript/TypeScript code."""
        symbols = []

        def walk(node, current_prefix=""):
            if node.type == "function_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = self._node_text(name_node, content)
                    params_node = node.child_by_field_name("parameters")
                    params = self._node_text(params_node, content) if params_node else "()"
                    symbols.append(Symbol(
                        name=name,
                        qualified_name=f"{current_prefix}{name}" if current_prefix else name,
                        kind="function",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"function {name}{params}",
                    ))

            elif node.type == "class_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = self._node_text(name_node, content)
                    qualified = f"{current_prefix}{name}" if current_prefix else name
                    class_symbol = Symbol(
                        name=name,
                        qualified_name=qualified,
                        kind="class",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"class {name}",
                    )

                    # Extract methods from class body
                    body = node.child_by_field_name("body")
                    if body:
                        for child in body.children:
                            if child.type == "method_definition":
                                method_name_node = child.child_by_field_name("name")
                                if method_name_node:
                                    method_name = self._node_text(method_name_node, content)
                                    params_node = child.child_by_field_name("parameters")
                                    params = self._node_text(params_node, content) if params_node else "()"
                                    class_symbol.children.append(Symbol(
                                        name=method_name,
                                        qualified_name=f"{qualified}.{method_name}",
                                        kind="method",
                                        start_line=child.start_point[0] + 1,
                                        end_line=child.end_point[0] + 1,
                                        signature=f"{method_name}{params}",
                                    ))

                    symbols.append(class_symbol)

            elif node.type in ("lexical_declaration", "variable_declaration"):
                # const foo = () => {} or const foo = function() {}
                for child in node.children:
                    if child.type == "variable_declarator":
                        name_node = child.child_by_field_name("name")
                        value_node = child.child_by_field_name("value")
                        if name_node and value_node and value_node.type in ("arrow_function", "function"):
                            name = self._node_text(name_node, content)
                            symbols.append(Symbol(
                                name=name,
                                qualified_name=f"{current_prefix}{name}" if current_prefix else name,
                                kind="function",
                                start_line=node.start_point[0] + 1,
                                end_line=node.end_point[0] + 1,
                                signature=f"const {name} = ...",
                            ))

            for child in node.children:
                walk(child, current_prefix)

        walk(root)
        return symbols

    def _extract_js_imports(self, root, content: str) -> list[Import]:
        """Extract JavaScript/TypeScript imports."""
        imports = []

        def walk(node):
            if node.type == "import_statement":
                source_node = node.child_by_field_name("source")
                if source_node:
                    module = self._node_text(source_node, content).strip("'\"")
                    imported_symbols = []

                    # Get imported names
                    for child in node.children:
                        if child.type == "import_clause":
                            for spec in child.children:
                                if spec.type == "identifier":
                                    imported_symbols.append(self._node_text(spec, content))
                                elif spec.type == "named_imports":
                                    for import_spec in spec.children:
                                        if import_spec.type == "import_specifier":
                                            name_node = import_spec.child_by_field_name("name")
                                            if name_node:
                                                imported_symbols.append(self._node_text(name_node, content))

                    imports.append(Import(
                        module=module,
                        line=node.start_point[0] + 1,
                        symbols=imported_symbols if imported_symbols else None,
                    ))

            for child in node.children:
                walk(child)

        walk(root)
        return imports

    # --- Go extraction ---

    def _extract_go_symbols(self, root, content: str) -> list[Symbol]:
        """Extract symbols from Go code."""
        symbols = []

        for node in root.children:
            if node.type == "function_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = self._node_text(name_node, content)
                    params_node = node.child_by_field_name("parameters")
                    params = self._node_text(params_node, content) if params_node else "()"
                    result_node = node.child_by_field_name("result")
                    result = f" {self._node_text(result_node, content)}" if result_node else ""

                    symbols.append(Symbol(
                        name=name,
                        qualified_name=name,
                        kind="function",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"func {name}{params}{result}",
                    ))

            elif node.type == "method_declaration":
                name_node = node.child_by_field_name("name")
                receiver_node = node.child_by_field_name("receiver")
                if name_node:
                    name = self._node_text(name_node, content)
                    receiver = self._node_text(receiver_node, content) if receiver_node else ""
                    params_node = node.child_by_field_name("parameters")
                    params = self._node_text(params_node, content) if params_node else "()"

                    # Extract receiver type
                    receiver_type = ""
                    if receiver_node:
                        for child in receiver_node.children:
                            if child.type in ("type_identifier", "pointer_type"):
                                receiver_type = self._node_text(child, content).lstrip("*")
                                break

                    symbols.append(Symbol(
                        name=name,
                        qualified_name=f"{receiver_type}.{name}" if receiver_type else name,
                        kind="method",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"func {receiver} {name}{params}",
                    ))

            elif node.type == "type_declaration":
                for spec in node.children:
                    if spec.type == "type_spec":
                        name_node = spec.child_by_field_name("name")
                        type_node = spec.child_by_field_name("type")
                        if name_node:
                            name = self._node_text(name_node, content)
                            kind = "struct" if type_node and type_node.type == "struct_type" else "type"
                            symbols.append(Symbol(
                                name=name,
                                qualified_name=name,
                                kind=kind,
                                start_line=spec.start_point[0] + 1,
                                end_line=spec.end_point[0] + 1,
                                signature=f"type {name}",
                            ))

        return symbols

    def _extract_go_imports(self, root, content: str) -> list[Import]:
        """Extract Go imports."""
        imports = []

        for node in root.children:
            if node.type == "import_declaration":
                for spec in node.children:
                    if spec.type == "import_spec":
                        path_node = spec.child_by_field_name("path")
                        if path_node:
                            imports.append(Import(
                                module=self._node_text(path_node, content).strip('"'),
                                line=spec.start_point[0] + 1,
                            ))
                    elif spec.type == "import_spec_list":
                        for import_spec in spec.children:
                            if import_spec.type == "import_spec":
                                path_node = import_spec.child_by_field_name("path")
                                if path_node:
                                    imports.append(Import(
                                        module=self._node_text(path_node, content).strip('"'),
                                        line=import_spec.start_point[0] + 1,
                                    ))

        return imports

    # --- Rust extraction ---

    def _extract_rust_symbols(self, root, content: str) -> list[Symbol]:
        """Extract symbols from Rust code."""
        symbols = []

        def walk(node, prefix=""):
            if node.type == "function_item":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = self._node_text(name_node, content)
                    params_node = node.child_by_field_name("parameters")
                    params = self._node_text(params_node, content) if params_node else "()"
                    return_node = node.child_by_field_name("return_type")
                    return_type = f" -> {self._node_text(return_node, content)}" if return_node else ""

                    symbols.append(Symbol(
                        name=name,
                        qualified_name=f"{prefix}{name}" if prefix else name,
                        kind="function",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"fn {name}{params}{return_type}",
                    ))

            elif node.type in ("struct_item", "enum_item"):
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = self._node_text(name_node, content)
                    kind = "struct" if node.type == "struct_item" else "enum"
                    symbols.append(Symbol(
                        name=name,
                        qualified_name=f"{prefix}{name}" if prefix else name,
                        kind=kind,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"{kind} {name}",
                    ))

            elif node.type == "impl_item":
                # Extract methods from impl block
                type_node = node.child_by_field_name("type")
                impl_type = self._node_text(type_node, content) if type_node else ""

                body = node.child_by_field_name("body")
                if body:
                    for child in body.children:
                        if child.type == "function_item":
                            name_node = child.child_by_field_name("name")
                            if name_node:
                                name = self._node_text(name_node, content)
                                params_node = child.child_by_field_name("parameters")
                                params = self._node_text(params_node, content) if params_node else "()"
                                symbols.append(Symbol(
                                    name=name,
                                    qualified_name=f"{impl_type}::{name}",
                                    kind="method",
                                    start_line=child.start_point[0] + 1,
                                    end_line=child.end_point[0] + 1,
                                    signature=f"fn {name}{params}",
                                ))

            for child in node.children:
                walk(child, prefix)

        walk(root)
        return symbols

    def _extract_rust_imports(self, root, content: str) -> list[Import]:
        """Extract Rust use statements."""
        imports = []

        def walk(node):
            if node.type == "use_declaration":
                # Simplified: just get the full use path
                for child in node.children:
                    if child.type in ("scoped_identifier", "identifier", "use_wildcard", "use_list"):
                        imports.append(Import(
                            module=self._node_text(child, content),
                            line=node.start_point[0] + 1,
                        ))
                        break

            for child in node.children:
                walk(child)

        walk(root)
        return imports

    # --- Java extraction ---

    def _extract_java_symbols(self, root, content: str) -> list[Symbol]:
        """Extract symbols from Java code."""
        symbols = []

        def walk(node, prefix=""):
            if node.type == "class_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = self._node_text(name_node, content)
                    qualified = f"{prefix}{name}" if prefix else name
                    class_symbol = Symbol(
                        name=name,
                        qualified_name=qualified,
                        kind="class",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        signature=f"class {name}",
                    )

                    # Extract methods
                    body = node.child_by_field_name("body")
                    if body:
                        for child in body.children:
                            if child.type == "method_declaration":
                                method_name_node = child.child_by_field_name("name")
                                if method_name_node:
                                    method_name = self._node_text(method_name_node, content)
                                    params_node = child.child_by_field_name("parameters")
                                    params = self._node_text(params_node, content) if params_node else "()"
                                    type_node = child.child_by_field_name("type")
                                    return_type = self._node_text(type_node, content) if type_node else "void"
                                    class_symbol.children.append(Symbol(
                                        name=method_name,
                                        qualified_name=f"{qualified}.{method_name}",
                                        kind="method",
                                        start_line=child.start_point[0] + 1,
                                        end_line=child.end_point[0] + 1,
                                        signature=f"{return_type} {method_name}{params}",
                                    ))

                    symbols.append(class_symbol)

            for child in node.children:
                walk(child, prefix)

        walk(root)
        return symbols

    # --- Generic/fallback extraction ---

    def _extract_generic_symbols(self, root, content: str) -> list[Symbol]:
        """Fallback symbol extraction for unsupported languages."""
        symbols = []
        # Just find common patterns - functions, classes
        # This is a simplified fallback
        return symbols

    # --- Helpers ---

    def _node_text(self, node, content: str) -> str:
        """Get text content of a node."""
        return content[node.start_byte:node.end_byte]

    def _get_call_name(self, node, content: str) -> str | None:
        """Extract function name from a call expression."""
        # Try to find the function being called
        function_node = node.child_by_field_name("function")
        if function_node:
            if function_node.type == "identifier":
                return self._node_text(function_node, content)
            elif function_node.type in ("member_expression", "attribute"):
                # obj.method() - get the method name
                property_node = function_node.child_by_field_name("property") or function_node.child_by_field_name("attribute")
                if property_node:
                    return self._node_text(property_node, content)
        return None


# Global singleton
treesitter_service = TreeSitterService()
