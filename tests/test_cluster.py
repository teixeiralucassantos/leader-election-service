import pytest

from leader_election.cluster import Cluster, NodeAlreadyExistsError, UnknownNodeError


def make_clock(start=1000.0):
    state = {"now": start}

    def clock():
        return state["now"]

    def advance(seconds):
        state["now"] += seconds

    return clock, advance


def test_election_picks_highest_priority_alive_node():
    clock, _ = make_clock()
    cluster = Cluster(heartbeat_timeout=10, clock=clock)
    cluster.register_node("node-a", priority=1)
    cluster.register_node("node-b", priority=5)
    cluster.register_node("node-c", priority=3)

    result = cluster.trigger_election()

    assert result.leader_id == "node-b"
    assert result.participants == ["node-a", "node-b", "node-c"]


def test_registering_duplicate_node_raises():
    cluster = Cluster()
    cluster.register_node("node-a", priority=1)
    with pytest.raises(NodeAlreadyExistsError):
        cluster.register_node("node-a", priority=2)


def test_heartbeat_on_unknown_node_raises():
    cluster = Cluster()
    with pytest.raises(UnknownNodeError):
        cluster.heartbeat("ghost")


def test_node_without_recent_heartbeat_is_excluded_from_election():
    clock, advance = make_clock()
    cluster = Cluster(heartbeat_timeout=5, clock=clock)
    cluster.register_node("node-a", priority=1)
    cluster.register_node("node-b", priority=5)

    advance(10)  # ambos os nos ficariam sem heartbeat recente
    cluster.heartbeat("node-a")  # node-a renova just-in-time, node-b nao

    result = cluster.trigger_election()
    assert result.leader_id == "node-a"
    assert "node-b" not in result.participants


def test_heartbeat_keeps_node_alive_across_time():
    clock, advance = make_clock()
    cluster = Cluster(heartbeat_timeout=5, clock=clock)
    cluster.register_node("node-a", priority=1)
    cluster.register_node("node-b", priority=5)

    advance(3)
    cluster.heartbeat("node-b")
    advance(3)

    result = cluster.trigger_election()
    assert result.leader_id == "node-b"


def test_mark_failed_excludes_node_immediately():
    clock, _ = make_clock()
    cluster = Cluster(heartbeat_timeout=100, clock=clock)
    cluster.register_node("node-a", priority=1)
    cluster.register_node("node-b", priority=5)

    cluster.mark_failed("node-b")

    result = cluster.trigger_election()
    assert result.leader_id == "node-a"


def test_election_with_no_alive_nodes_returns_no_leader():
    clock, _ = make_clock()
    cluster = Cluster(heartbeat_timeout=100, clock=clock)
    cluster.register_node("node-a", priority=1)
    cluster.mark_failed("node-a")

    result = cluster.trigger_election()
    assert result.leader_id is None
    assert result.participants == []


def test_current_leader_returns_none_before_any_election():
    cluster = Cluster()
    cluster.register_node("node-a", priority=1)
    assert cluster.current_leader() is None


def test_current_leader_becomes_none_if_leader_dies_after_election():
    clock, advance = make_clock()
    cluster = Cluster(heartbeat_timeout=5, clock=clock)
    cluster.register_node("node-a", priority=1)
    cluster.register_node("node-b", priority=5)
    cluster.trigger_election()
    assert cluster.current_leader() == "node-b"

    advance(10)  # lider para de enviar heartbeat
    assert cluster.current_leader() is None


def test_ensure_leader_triggers_new_election_when_leader_unhealthy():
    clock, advance = make_clock()
    cluster = Cluster(heartbeat_timeout=5, clock=clock)
    cluster.register_node("node-a", priority=1)
    cluster.register_node("node-b", priority=5)
    cluster.trigger_election()

    advance(10)
    cluster.heartbeat("node-a")  # apenas node-a continua vivo

    leader = cluster.ensure_leader()
    assert leader == "node-a"


def test_term_number_increments_on_each_election():
    cluster = Cluster()
    cluster.register_node("node-a", priority=1)
    r1 = cluster.trigger_election()
    r2 = cluster.trigger_election()
    assert r2.term == r1.term + 1


def test_tie_breaks_by_node_id_deterministically():
    cluster = Cluster()
    cluster.register_node("node-z", priority=5)
    cluster.register_node("node-a", priority=5)
    result = cluster.trigger_election()
    assert result.leader_id == "node-z"
