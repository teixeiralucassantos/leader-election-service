from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional
import time


class NodeAlreadyExistsError(Exception):
    pass


class UnknownNodeError(Exception):
    pass


@dataclass
class NodeState:
    node_id: str
    priority: int
    alive: bool = True
    last_heartbeat: float = 0.0


@dataclass
class ElectionResult:
    term: int
    leader_id: Optional[str]
    participants: List[str] = field(default_factory=list)


class Cluster:
    """Simula um cluster que elege um lider via algoritmo Bully.

    Cada no tem uma prioridade (ex: id numerico, ou qualquer criterio de
    desempate estavel). Quando uma eleicao e disparada, o no vivo com a
    maior prioridade entre os participantes vence e se torna lider para o
    termo atual. Nos sao considerados "vivos" se seu ultimo heartbeat
    registrado estiver dentro da janela `heartbeat_timeout`, segundo o
    relogio injetavel -- isso permite testar deterministicamente cenarios
    de falha e particao sem sleep real.
    """

    def __init__(self, heartbeat_timeout: float = 5.0, clock: Callable[[], float] = None):
        self._clock = clock or time.time
        self._heartbeat_timeout = heartbeat_timeout
        self._nodes: Dict[str, NodeState] = {}
        self._current_term = 0
        self._current_leader: Optional[str] = None

    def register_node(self, node_id: str, priority: int) -> None:
        if node_id in self._nodes:
            raise NodeAlreadyExistsError(f"no '{node_id}' ja registrado")
        self._nodes[node_id] = NodeState(node_id=node_id, priority=priority, last_heartbeat=self._clock())

    def heartbeat(self, node_id: str) -> None:
        if node_id not in self._nodes:
            raise UnknownNodeError(f"no desconhecido: '{node_id}'")
        self._nodes[node_id].last_heartbeat = self._clock()
        self._nodes[node_id].alive = True

    def mark_failed(self, node_id: str) -> None:
        """Marca um no como falho explicitamente (ex: crash detectado por outro meio)."""
        if node_id not in self._nodes:
            raise UnknownNodeError(f"no desconhecido: '{node_id}'")
        self._nodes[node_id].alive = False

    def _is_alive(self, node: NodeState) -> bool:
        if not node.alive:
            return False
        return (self._clock() - node.last_heartbeat) <= self._heartbeat_timeout

    def alive_nodes(self) -> List[str]:
        return [n.node_id for n in self._nodes.values() if self._is_alive(n)]

    def current_leader(self) -> Optional[str]:
        if self._current_leader is None:
            return None
        node = self._nodes.get(self._current_leader)
        if node is None or not self._is_alive(node):
            return None
        return self._current_leader

    def trigger_election(self) -> ElectionResult:
        """Executa uma rodada de eleicao Bully: vence o no vivo de maior prioridade."""
        candidates = [self._nodes[nid] for nid in self.alive_nodes()]
        self._current_term += 1
        if not candidates:
            self._current_leader = None
            return ElectionResult(term=self._current_term, leader_id=None, participants=[])
        winner = max(candidates, key=lambda n: (n.priority, n.node_id))
        self._current_leader = winner.node_id
        return ElectionResult(
            term=self._current_term,
            leader_id=winner.node_id,
            participants=sorted(n.node_id for n in candidates),
        )

    def ensure_leader(self) -> Optional[str]:
        """Retorna o lider atual se saudavel; dispara nova eleicao automaticamente se nao."""
        leader = self.current_leader()
        if leader is not None:
            return leader
        result = self.trigger_election()
        return result.leader_id
