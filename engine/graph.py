"""
A small, dependency-free property graph.

Design intent (maps to constraint 2 — traceability):
  * Every Node and every Edge carries a Provenance record.
  * The graph is the ONLY place limits, positions and relationships live, so the
    computation layer is forced to traverse it (it cannot read the CSV/PDF again).
  * All iteration is deterministically ordered (sorted by id) so that any
    traversal — and therefore any emitted graph_path string — is byte-stable
    across runs (constraint 1 — reproducibility).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, asdict
from typing import Iterable, Optional


@dataclass(frozen=True)
class Provenance:
    """Where a node/edge came from. Attached to EVERYTHING in the graph."""
    source_doc: str
    page: Optional[int]
    chunk_id: str
    ingested_at: str
    extraction_confidence: float

    def as_citation(self, passage_summary: str) -> dict:
        return {
            "source_doc": self.source_doc,
            "page": self.page,
            "chunk_id": self.chunk_id,
            "passage_summary": passage_summary,
            "extraction_confidence": self.extraction_confidence,
        }


@dataclass
class Node:
    id: str
    label: str                      # e.g. "AssetClass", "Position", "RiskMetric"
    props: dict = field(default_factory=dict)
    prov: Optional[Provenance] = None


@dataclass
class Edge:
    src: str
    dst: str
    rel: str                        # e.g. "IN_ASSET_CLASS", "CONTRIBUTES_TO"
    props: dict = field(default_factory=dict)
    prov: Optional[Provenance] = None


class Graph:
    def __init__(self) -> None:
        self._nodes: dict[str, Node] = {}
        self._edges: list[Edge] = []
        self._out: dict[str, list[int]] = defaultdict(list)   # src -> edge indices
        self._in: dict[str, list[int]] = defaultdict(list)    # dst -> edge indices

    # ---- construction ----------------------------------------------------
    def add_node(self, node: Node) -> Node:
        if node.id in self._nodes:
            raise ValueError(f"duplicate node id: {node.id}")
        self._nodes[node.id] = node
        return node

    def add_edge(self, edge: Edge) -> Edge:
        if edge.src not in self._nodes or edge.dst not in self._nodes:
            raise ValueError(f"edge references missing node: {edge.src}->{edge.dst}")
        idx = len(self._edges)
        self._edges.append(edge)
        self._out[edge.src].append(idx)
        self._in[edge.dst].append(idx)
        return edge

    # ---- access ----------------------------------------------------------
    def node(self, node_id: str) -> Node:
        if node_id not in self._nodes:
            raise KeyError(f"no such node: {node_id}")
        return self._nodes[node_id]

    def has_node(self, node_id: str) -> bool:
        return node_id in self._nodes

    def nodes(self, label: Optional[str] = None) -> list[Node]:
        ns = [n for n in self._nodes.values() if label is None or n.label == label]
        return sorted(ns, key=lambda n: n.id)

    def out_edges(self, node_id: str, rel: Optional[str] = None) -> list[Edge]:
        es = [self._edges[i] for i in self._out.get(node_id, [])]
        if rel is not None:
            es = [e for e in es if e.rel == rel]
        return sorted(es, key=lambda e: (e.rel, e.dst))

    def in_edges(self, node_id: str, rel: Optional[str] = None) -> list[Edge]:
        es = [self._edges[i] for i in self._in.get(node_id, [])]
        if rel is not None:
            es = [e for e in es if e.rel == rel]
        return sorted(es, key=lambda e: (e.rel, e.src))

    # ---- typed traversals used by the computation layer ------------------
    def sources_of(self, dst_id: str, rel: str) -> list[Node]:
        """All nodes X where (X)-[:rel]->(dst)."""
        return sorted((self.node(e.src) for e in self.in_edges(dst_id, rel)),
                      key=lambda n: n.id)

    def targets_of(self, src_id: str, rel: str) -> list[Node]:
        """All nodes X where (src)-[:rel]->(X)."""
        return sorted((self.node(e.dst) for e in self.out_edges(src_id, rel)),
                      key=lambda n: n.id)

    # ---- export (for the audit log / debugging) --------------------------
    def summary(self) -> dict:
        labels: dict[str, int] = defaultdict(int)
        for n in self._nodes.values():
            labels[n.label] += 1
        rels: dict[str, int] = defaultdict(int)
        for e in self._edges:
            rels[e.rel] += 1
        return {
            "node_count": len(self._nodes),
            "edge_count": len(self._edges),
            "nodes_by_label": dict(sorted(labels.items())),
            "edges_by_rel": dict(sorted(rels.items())),
        }

    def low_confidence_nodes(self, threshold: float) -> list[Node]:
        out = [n for n in self._nodes.values()
               if n.prov is not None and n.prov.extraction_confidence < threshold]
        return sorted(out, key=lambda n: n.id)


# ---- helpers to render Cypher-like path strings -------------------------
def fmt_node(n: Node) -> str:
    return f"({n.label}:{n.id})"


def path(*steps: object) -> str:
    """
    Build a Cypher-like path string from an alternating sequence of
    Node, rel(str|('rel','<'|'>')), Node, ...
    Direction defaults to forward ('>').
    """
    parts: list[str] = []
    for i, s in enumerate(steps):
        if isinstance(s, Node):
            parts.append(fmt_node(s))
        elif isinstance(s, tuple):
            rel, direction = s
            parts.append(f"<-[:{rel}]-" if direction == "<" else f"-[:{rel}]->")
        elif isinstance(s, str):
            parts.append(f"-[:{s}]->")
        else:
            raise TypeError(f"bad path step: {s!r}")
    return "".join(parts)
