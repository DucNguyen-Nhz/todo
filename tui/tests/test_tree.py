from dataclasses import dataclass

from src.todo.tui.tree import (
    ancestors,
    build_rows,
    children_of,
    descendant_ids,
    filter_with_ancestors,
)


@dataclass
class N:
    id: int
    parent_id: int | None
    label: str
    position: int = 0


ITEMS = [
    N(1, None, "Personal"),
    N(2, 1, "Home"),
    N(3, 1, "Health"),
    N(4, None, "Work"),
    N(5, 4, "Backend"),
    N(6, 5, "Deep"),
    N(7, None, "Side"),
]


def labels(rows):
    return [(r.item.label, r.depth, r.has_children, r.expanded) for r in rows]


def test_build_rows_depth_first_in_input_order():
    rows = build_rows(ITEMS)
    assert [r.item.id for r in rows] == [1, 2, 3, 4, 5, 6, 7]
    assert labels(rows)[:3] == [("Personal", 0, True, True), ("Home", 1, False, True), ("Health", 1, False, True)]
    assert rows[5].depth == 2


def test_build_rows_interleaved_flat_list_groups_by_parent():
    shuffled = [ITEMS[i] for i in (6, 4, 1, 0, 5, 3, 2)]
    rows = build_rows(shuffled)
    # Top-level order follows input order: Side, Personal, Work.
    assert [r.item.id for r in rows if r.depth == 0] == [7, 1, 4]
    assert [r.item.id for r in rows] == [7, 1, 2, 3, 4, 5, 6]


def test_collapsed_hides_descendants():
    rows = build_rows(ITEMS, {1, 5})
    assert [r.item.id for r in rows] == [1, 4, 5, 7]
    assert rows[0].expanded is False and rows[0].has_children is True


def test_orphans_shown_at_top_level():
    rows = build_rows([N(10, 99, "orphan"), N(11, 10, "kid")])
    assert [(r.item.id, r.depth) for r in rows] == [(10, 0), (11, 1)]


def test_cycle_does_not_loop():
    rows = build_rows([N(1, 2, "a"), N(2, 1, "b")])
    assert rows == []  # neither is a root; nothing reachable, but no infinite loop


def test_filter_with_ancestors():
    out = filter_with_ancestors(ITEMS, lambda n: "deep" in n.label.lower())
    assert [n.id for n in out] == [4, 5, 6]


def test_helpers():
    assert descendant_ids(ITEMS, 4) == {5, 6}
    assert descendant_ids(ITEMS, 7) == set()
    assert [a.id for a in ancestors(ITEMS, 6)] == [4, 5]
    assert [c.id for c in children_of(ITEMS, 1)] == [2, 3]
