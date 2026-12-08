#!/usr/bin/env python3
"""Render one seat's identity card (Crew, 2026-11-21; v5 format 2026-12-08): column 1 from charters/seats.yaml,
the rest from charters/cards/<id>.yaml, with the common part (charters/card-common.yaml: walls and promises
every card shares, and those of the card's layer) written once and joined in here.
Prints at most one screen (MAX_LINES); exits 1 when the card is longer or the seat is unknown.
Usage: render-card.py <seat id> | render-card.py --all (checks every card).
The session-start hook (claude/hooks/seat-card.py) imports render_lines() so both print the same card."""
import pathlib, sys, yaml
root = pathlib.Path(__file__).resolve().parents[1] / 'charters'
_t = yaml.safe_load((root / 'seats.yaml').read_text())
seats = {s['id']: s for s in _t['seats'] + (_t.get('temporary') or []) + (_t.get('outside_seats') or []) if 'id' in s}
MAX_LINES = 50  # v5 (12-08) adds 位置、自举、服务、公共 lines: 40 was the six-column card
SECTIONS = (('我握的', 'owns'), ('对外答应的口子', 'promises'), ('我自己定、不用问', 'decide_alone'),
            ('别人来问我必须答', 'must_answer'))
SELF_BUILD = (('在造', 'building'), ('靠', 'uses_base'), ('阶段', 'stage'), ('毕业标准', 'graduate_when'))


def load_common(base=root):
    p = base / 'card-common.yaml'
    return (yaml.safe_load(p.read_text()) or {}) if p.exists() else {}


def layer_of(card):
    """axis, deliver, govern or base (v5 3.1); None for a card not yet classified. A card with both (the
    coordinator: axis, and the deliver wheel's planning station since 12-07) is read by its wheel."""
    return card.get('wheel') or card.get('layer')


def _items(v):
    return [] if v is None else [v] if isinstance(v, str) else list(v)


def render_lines(row, card, common=None):
    """The card as printed. row: the roster row (id or seat, title, kind, domain, harness, invited_by, works_for)."""
    common = common or {}
    sid = row.get('id') or row.get('seat')
    kind = row.get('kind')
    if kind == 'owner':
        who = '主人席位'
    elif kind == 'outside':
        who = '不占席位'
    elif kind == 'contract':
        who = '合同席位'
    else:
        who = f"临时席位（{row.get('invited_by') or '-'} 请来，为 {row.get('works_for') or '-'} 干）"
    title = f"{row['title']} · " if row.get('title') else ''
    L = [f"【{sid}】{title}{who} · 领域 {row.get('domain_id') or row.get('domain') or '-'} · 坐的是 {row.get('harness') or '-'}（{str(card.get('as_of', ''))[:10]}）"]
    layer = layer_of(card)
    if layer:
        names = common.get('layer_names') or {}
        where = names.get(layer, layer)
        if card.get('wheel') and card.get('layer'):
            where = f"{names.get(card['layer'], card['layer'])} · {where}"
        if card.get('station'):
            where += f" · {card['station']}"
        L.append(f"位置：{common.get('phase') or '-'}期 · {where}")
    L.append('合约：' + '；'.join(str(x) for x in card.get('laws') or []))
    sb = card.get('self_build') or {}
    if sb:
        L.append('自举：' + '；'.join(f'{t} {sb[k]}' for t, k in SELF_BUILD if sb.get(k)))
    if card.get('for_business'):
        L.append(f"接业务后：{card['for_business']}")
    lc = common.get(layer) or {} if layer else {}
    for t, k in (('拉什么', 'pulls_from'), ('放什么', 'drops_into')):
        xs = _items(card.get(k)) + _items(lc.get(k))
        if xs:
            L.append(f'{t}：' + '；'.join(str(x) for x in xs))
    if card.get('cadence'):
        L.append(f"节奏：{card['cadence']}")
    for t, k in (('服务', 'serves'), ('对外承诺', 'contract'), ('用', 'uses')):
        xs = _items(card.get(k))
        if xs:
            L.append(f'{t}：' + '；'.join(str(x) for x in xs))
    if layer == 'base' and lc.get('self_in_wheels'):
        L.append(str(lc['self_in_wheels']))
    for t, k in SECTIONS:
        L.append(f'{t}：'); L += ['  - ' + str(x) for x in _items(card.get(k))]
        if k == 'promises' and layer:
            L.append('  - 公共：' + '；'.join(str(x).replace('<本席位 id>', str(sid)) for x in _items((common.get('all') or {}).get('promises'))))
    axis_walls = _items((common.get('axis') or {}).get('walls')) if card.get('wheel') and card.get('layer') == 'axis' else []
    # layer_walls on a card replaces its layer's common walls (0-2-catalog narrows 「只提供，不决定」, owner_said 4be473e9).
    layer_walls = _items(card['layer_walls']) if 'layer_walls' in card else _items(lc.get('walls'))
    L.append('墙：'); L += ['  - ' + str(x) for x in _items(card.get('walls')) + layer_walls + axis_walls]
    if layer:
        L.append('  - 公共：' + '；'.join(str(x) for x in _items((common.get('all') or {}).get('walls'))))
    L.append('不是我的：')
    L += [f"  - {x['what']} → {x['to']}" for x in _items(card.get('not_mine')) if isinstance(x, dict)]
    if lc.get('not_mine'):
        L.append('  - 公共：' + '；'.join(f"{x['what']} → {x['to']}" for x in _items(lc.get('not_mine')) if isinstance(x, dict)))
    return L


def card(i):
    row = seats[i]
    c = yaml.safe_load((root / 'cards' / f'{i}.yaml').read_text())
    return render_lines(row, c, load_common())


if __name__ == '__main__':
    ids = sorted(p.stem for p in (root / 'cards').glob('*.yaml')) if sys.argv[1:] == ['--all'] else sys.argv[1:]
    bad = 0
    for i in ids:
        L = card(i)
        if len(L) > MAX_LINES: print(f'{i}: {len(L)} lines, over one screen', file=sys.stderr); bad = 1
        if sys.argv[1:] != ['--all']: print('\n'.join(L))
    print(f'cards ok: {len(ids)}') if sys.argv[1:] == ['--all'] and not bad else None
    sys.exit(bad)
