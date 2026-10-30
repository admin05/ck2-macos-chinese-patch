"""Attach text-specific review decisions without hiding raw audit candidates."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

KINDS = ('literal_latin', 'placeholder_mismatch')
REVIEW_FILE = Path(__file__).resolve().parents[1] / 'localisation/quality-decisions.json'


def fingerprint(entry: dict) -> str:
    """Any change to the original, translation or source requires a fresh review."""
    payload = [entry[field] for field in ('source_file', 'key', 'english', 'translation')]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode('utf-8')).hexdigest()


def load_decisions(path: Path = REVIEW_FILE) -> list[dict]:
    document = json.loads(path.read_text(encoding='utf-8'))
    if document.get('schema_version') != 1:
        raise ValueError('unsupported quality review schema')
    seen = set()
    for row in document['decisions']:
        identity = (row['kind'], row['key'])
        if row['kind'] not in KINDS or identity in seen:
            raise ValueError(f'invalid or duplicate quality decision: {identity}')
        if not row['reason'].strip() or len(row['sha256']) != 64:
            raise ValueError(f'incomplete quality decision: {identity}')
        seen.add(identity)
    return document['decisions']


def apply_decisions(candidates: dict[str, list[dict]], decisions: list[dict],
                    sample_limit: int) -> dict:
    indexed = {(row['kind'], row['key']): row for row in decisions}
    matched, stale, result = set(), [], {}
    for kind in KINDS:
        reviewed, pending = [], []
        for entry in candidates[kind]:
            identity = (kind, entry['key'])
            row = indexed.get(identity)
            if row and row['sha256'] == fingerprint(entry):
                reviewed.append({**entry, 'review_reason': row['reason']})
                matched.add(identity)
            else:
                pending.append(entry)
                if row:
                    stale.append({'kind': kind, 'key': entry['key'],
                                  'reason': 'source or translation changed'})
                    matched.add(identity)
        result[f'reviewed_{kind}_candidates'] = len(reviewed)
        result[f'unreviewed_{kind}_candidates'] = len(pending)
        result[f'unreviewed_{kind}_examples'] = pending[:sample_limit]
        result[f'reviewed_{kind}_examples'] = reviewed[:sample_limit]
    for identity in sorted(set(indexed) - matched):
        stale.append({'kind': identity[0], 'key': identity[1],
                      'reason': 'candidate no longer present; remove obsolete decision'})
    result['stale_review_decisions'] = stale
    return result
