"""
Component-id validation for findings.

Every finding's ``affected_components`` should resolve to an id from the
component-extraction stage. Hallucinated component names are a common
failure mode in LLM output; this module filters or flags them rather than
silently passing them through to the UI.

Return contract: always returns (valid_component_ids, unresolved_names).
The caller chooses what to do with unresolved names (drop the finding,
mark low_confidence, etc.).
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Set, Tuple


def _component_identifiers(components: Iterable[Any]) -> Dict[str, str]:
    """Build a lowercased lookup from any of {id, name} to canonical id."""
    lookup: Dict[str, str] = {}
    for comp in components or []:
        if isinstance(comp, dict):
            cid = comp.get("id")
            name = comp.get("name")
        else:
            cid = getattr(comp, "id", None)
            name = getattr(comp, "name", None)
        canonical = cid or name
        if not canonical:
            continue
        canonical = str(canonical)
        if cid:
            lookup[str(cid).strip().lower()] = canonical
        if name:
            lookup[str(name).strip().lower()] = canonical
    return lookup


def validate_affected_components(
    finding: Dict[str, Any],
    components: Iterable[Any],
) -> Tuple[List[str], List[str]]:
    """Resolve ``finding['affected_components']`` against known components.

    Args:
        finding: Dict representation of a finding.
        components: Iterable of Component models or dicts with ``id``/``name``.

    Returns:
        (resolved_ids, unresolved_names)
    """
    lookup = _component_identifiers(components)
    raw = finding.get("affected_components", []) or []
    if isinstance(raw, str):
        raw = [raw]

    resolved: List[str] = []
    unresolved: List[str] = []
    seen: Set[str] = set()
    for entry in raw:
        if not entry:
            continue
        key = str(entry).strip().lower()
        canonical = lookup.get(key)
        if canonical:
            if canonical not in seen:
                resolved.append(canonical)
                seen.add(canonical)
        else:
            unresolved.append(str(entry))
    return resolved, unresolved
