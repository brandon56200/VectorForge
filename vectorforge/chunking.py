from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from tree_sitter_languages import get_parser


@dataclass
class Chunk:
    """A syntactic code chunk extracted from a source file."""
    id: str
    text: str
    file_path: str
    start_line: int
    end_line: int
    metadata: Dict[str, Any] = field(default_factory=dict)


class TreeSitterChunker:
    """Simple chunker: find the largest semantic node that fits, chunk it."""
    
    # All semantic node types we care about (order doesn't matter)
    SEMANTIC_NODES = {
        "python": ["class_definition", "function_definition", "async_function_definition"],
        "javascript": ["class_declaration", "function_declaration", "method_definition", "arrow_function"],
        "typescript": ["class_declaration", "function_declaration", "method_definition", "arrow_function"],
        "go": ["type_declaration", "function_declaration", "method_declaration"],
        "java": ["class_declaration", "interface_declaration", "method_declaration", "constructor_declaration"],
        "c": ["function_definition"],
        "cpp": ["class_specifier", "struct_specifier", "function_definition"],
        "ruby": ["class", "method"],
    }
    
    def __init__(self, max_chunk_size: int = 500, size_unit: str = "lines"):
        self.max_chunk_size = max_chunk_size
        self.size_unit = size_unit
    
    def chunk_file(self, file_path: str, language: str, repo_id: str) -> List[Chunk]:
        """Parse file and return chunks using simple greedy algorithm."""
        language_key = language.lower()
        
        # Read and parse file
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            code = f.read()
        
        parser = get_parser(language_key)
        tree = parser.parse(code.encode("utf-8"))
        
        # Get all semantic nodes
        target_types = self.SEMANTIC_NODES.get(language_key, [])
        if not target_types:
            return self._fallback_chunk(code, file_path, language_key, repo_id)
        
        all_nodes = self._find_all_semantic_nodes(tree.root_node, target_types)
        
        # Greedy chunking: pick largest nodes that fit
        chunks = self._greedy_chunk(all_nodes, code, file_path, language_key, repo_id)
        
        return chunks or self._fallback_chunk(code, file_path, language_key, repo_id)
    
    def _find_all_semantic_nodes(self, root, target_types: List[str]) -> List:
        """Find ALL semantic nodes in the tree."""
        nodes = []
        
        def visit(node):
            if node.type in target_types:
                nodes.append(node)
            for child in node.children:
                visit(child)
        
        visit(root)
        return nodes
    
    def _greedy_chunk(self, nodes: List, code: str, file_path: str, language: str, repo_id: str) -> List[Chunk]:
        """Greedy algorithm: pick largest nodes that fit, avoid overlaps."""
        if not nodes:
            return []
        
        # Sort nodes by size (largest first)
        nodes_with_size = [(node, self._get_node_size(node, code)) for node in nodes]
        nodes_with_size.sort(key=lambda x: x[1], reverse=True)
        
        chunks = []
        used_ranges = []  # Track which parts of the file we've already chunked
        
        for node, size in nodes_with_size:
            # If node is too big
            if size > self.max_chunk_size:
                # Smart handling: if it's a class, skip it and let individual methods be processed
                # If it's not a class (e.g., giant function), force split it
                if node.type in ["class_definition", "class_declaration", "class_specifier", "interface_declaration"]:
                    # Skip oversized classes - their methods are already in our nodes list
                    # and will be processed individually by the greedy algorithm
                    continue
                else:
                    # Force split oversized functions/methods
                    split_chunks = self._force_split_node(node, code, file_path, language, repo_id)
                    for chunk in split_chunks:
                        if not self._overlaps_with_used_range(chunk.start_line, chunk.end_line, used_ranges):
                            chunks.append(chunk)
                            used_ranges.append((chunk.start_line, chunk.end_line))
                continue
            
            # Skip if this node overlaps with already chunked code
            node_start = node.start_point[0] + 1
            node_end = node.end_point[0] + 1
            if self._overlaps_with_used_range(node_start, node_end, used_ranges):
                continue
            
            # This node fits and doesn't overlap, chunk it!
            chunk = self._node_to_chunk(node, code, file_path, language, repo_id)
            chunks.append(chunk)
            used_ranges.append((node_start, node_end))
        
        return chunks
    
    def _overlaps_with_used_range(self, start: int, end: int, used_ranges: List) -> bool:
        """Check if a range overlaps with any used ranges."""
        for used_start, used_end in used_ranges:
            if not (end < used_start or start > used_end):  # Ranges overlap
                return True
        return False
    
    def _get_node_size(self, node, code: str) -> int:
        """Get the size of a node in the specified unit."""
        if self.size_unit == "lines":
            return node.end_point[0] - node.start_point[0] + 1
        elif self.size_unit == "characters":
            text = code[node.start_byte:node.end_byte]
            return len(text)
        else:  # tokens
            text = code[node.start_byte:node.end_byte]
            return len(text) // 4  # rough estimate
    
    def _node_to_chunk(self, node, code: str, file_path: str, language: str, repo_id: str) -> Chunk:
        """Convert AST node to Chunk."""
        text = code[node.start_byte:node.end_byte]
        return Chunk(
            id=str(uuid.uuid4()),
            text=text,
            file_path=file_path,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            metadata={
                "repo_id": repo_id,
                "language": language,
                "node_type": node.type,
                "strategy": "semantic",
                "size": self._get_node_size(node, code),
                "size_unit": self.size_unit,
            },
        )
    
    def _force_split_node(self, node, code: str, file_path: str, language: str, repo_id: str) -> List[Chunk]:
        """Split a node that's too big into smaller chunks."""
        text = code[node.start_byte:node.end_byte]
        start_line = node.start_point[0] + 1
        chunks = []
        
        if self.size_unit == "lines":
            lines = text.split('\n')
            for i in range(0, len(lines), self.max_chunk_size):
                chunk_lines = lines[i:i + self.max_chunk_size]
                chunk_text = '\n'.join(chunk_lines)
                chunks.append(Chunk(
                    id=str(uuid.uuid4()),
                    text=chunk_text,
                    file_path=file_path,
                    start_line=start_line + i,
                    end_line=start_line + i + len(chunk_lines) - 1,
                    metadata={
                        "repo_id": repo_id,
                        "language": language,
                        "node_type": node.type,
                        "strategy": "force_split",
                        "size": len(chunk_lines),
                        "size_unit": self.size_unit,
                    },
                ))
        else:
            # Character/token splitting
            chunk_size = self.max_chunk_size if self.size_unit == "characters" else self.max_chunk_size * 4
            for i in range(0, len(text), chunk_size):
                chunk_text = text[i:i + chunk_size]
                lines_before = text[:i].count('\n')
                lines_in_chunk = chunk_text.count('\n') + 1
                
                chunks.append(Chunk(
                    id=str(uuid.uuid4()),
                    text=chunk_text,
                    file_path=file_path,
                    start_line=start_line + lines_before,
                    end_line=start_line + lines_before + lines_in_chunk - 1,
                    metadata={
                        "repo_id": repo_id,
                        "language": language,
                        "node_type": node.type,
                        "strategy": "force_split",
                        "size": len(chunk_text) if self.size_unit == "characters" else len(chunk_text) // 4,
                        "size_unit": self.size_unit,
                    },
                ))
        
        return chunks
    
    def _fallback_chunk(self, code: str, file_path: str, language: str, repo_id: str) -> List[Chunk]:
        """Fallback: just split by size when no semantic nodes found."""
        chunks = []
        
        if self.size_unit == "lines":
            lines = code.split('\n')
            if len(lines) <= self.max_chunk_size:
                return [Chunk(
                    id=str(uuid.uuid4()),
                    text=code,
                    file_path=file_path,
                    start_line=1,
                    end_line=len(lines),
                    metadata={"repo_id": repo_id, "language": language, "strategy": "whole_file"}
                )]
            
            for i in range(0, len(lines), self.max_chunk_size):
                chunk_lines = lines[i:i + self.max_chunk_size]
                chunks.append(Chunk(
                    id=str(uuid.uuid4()),
                    text='\n'.join(chunk_lines),
                    file_path=file_path,
                    start_line=i + 1,
                    end_line=i + len(chunk_lines),
                    metadata={"repo_id": repo_id, "language": language, "strategy": "fallback_split"}
                ))
        else:
            # Character/token fallback
            chunk_size = self.max_chunk_size if self.size_unit == "characters" else self.max_chunk_size * 4
            for i in range(0, len(code), chunk_size):
                chunk_text = code[i:i + chunk_size]
                lines_before = code[:i].count('\n')
                lines_in_chunk = chunk_text.count('\n') + 1
                
                chunks.append(Chunk(
                    id=str(uuid.uuid4()),
                    text=chunk_text,
                    file_path=file_path,
                    start_line=lines_before + 1,
                    end_line=lines_before + lines_in_chunk,
                    metadata={"repo_id": repo_id, "language": language, "strategy": "fallback_split"}
                ))
        
        return chunks
