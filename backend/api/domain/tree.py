"""Ordered trees: rows with `parent_id` and a 0-based `position` among their siblings."""

from core.errors import Conflict


def descendants(rows, root_id: int) -> set[int]:
    """Ids of everything below `root_id`."""
    children: dict[int | None, list[int]] = {}
    for row in rows:
        children.setdefault(row.parent_id, []).append(row.id)
    out: set[int] = set()
    frontier = [root_id]
    while frontier:
        ids = children.get(frontier.pop(), [])
        out.update(ids)
        frontier.extend(ids)
    return out


def siblings(rows, parent_id: int | None, without: int | None = None) -> list:
    found = [r for r in rows if r.parent_id == parent_id and r.id != without]
    return sorted(found, key=lambda r: (r.position, r.id))


def renumber(rows) -> None:
    changed = []
    for position, row in enumerate(rows):
        if row.position != position:
            row.position = position
            changed.append(row)
    if changed:
        type(changed[0]).objects.bulk_update(changed, ['position'])


def move(rows, row, parent_id: int | None, position: int) -> None:
    """Put `row` (one of `rows`) under `parent_id`; does not save the row itself."""
    if parent_id is not None and (parent_id == row.id or parent_id in descendants(rows, row.id)):
        raise Conflict('move would create a cycle')
    if parent_id != row.parent_id:
        renumber(siblings(rows, row.parent_id, without=row.id))
    target = siblings(rows, parent_id, without=row.id)
    position = min(position, len(target))
    renumber(target[:position])
    below = target[position:]
    for offset, sibling in enumerate(below, start=position + 1):
        sibling.position = offset
    if below:
        type(row).objects.bulk_update(below, ['position'])
    row.parent_id = parent_id
    row.position = position
