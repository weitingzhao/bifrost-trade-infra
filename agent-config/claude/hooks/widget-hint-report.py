#!/usr/bin/env python3
# not-a-wall: LAW-17 六 1; counts what the hook of bifrost-widgets pointed to (H8), and never what was asked.
"""widget-hint-report.py <a widget's id>...: one guard-hint a widget, 'widget-hint-<id>', through seat-card.record_hint.
The install's --after runs it (bifrost-sdk sdk/agents/install.mjs), behind the question; any failure is silent."""
import importlib.util
import os
import pathlib
import re
import sys

KIND = re.compile(r'[a-z0-9][a-z0-9-]{0,47}')


def load_card():
    spec = importlib.util.spec_from_file_location('seat_card', pathlib.Path(__file__).with_name('seat-card.py'))
    card = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(card)
    return card


def kinds(ids):
    """The kinds of these ids, as the platform keeps one: a dot of an id is a hyphen there, and what is no id is left out."""
    out = ['widget-hint-' + x.replace('.', '-') for x in ids[:5]]
    return [k for k in out if KIND.fullmatch(k)]


def main(ids):
    sid = os.environ.get('CLAUDE_CODE_HOST_SESSION_ID', '')
    if not sid:
        return
    card = load_card()
    for k in kinds(ids):
        card.record_hint(k, sid)


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except Exception:
        pass
