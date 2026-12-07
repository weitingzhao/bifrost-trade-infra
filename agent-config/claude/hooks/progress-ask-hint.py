#!/usr/bin/env python3
# not-a-wall: LAW-17 六 1; a hint added to the prompt, never a refusal.
"""UserPromptSubmit probe: a question about progress gets a line pointing at the progress page.

Asking how things stand, what got done or where something is stuck is what the
progress-blocks skill answers with a #brief address opened in front of the user;
nothing triggered the skill but the model matching the question to the skill's
description, and on 2026-12-05 two lines answered such a question with paragraphs
instead (ISSUE-2 reading; UI chief's letter, 10-cockpit/S7). So:

- the prompt matches PROGRESS: one line of context names the skill and the address
  for this seat's own plan, and a hint 'progress-asked' is recorded;
- the turn before, if its prompt matched, is measured: its reply named a #brief
  address ('progress-reply-brief') or did not ('progress-reply-no-brief').
  The last such turn of a session is not measured.

Records go through seat-card.record_hint (POST /api/v1/bus/guard-hints). Any
failure is silent; the whole hook keeps under a probe's five seconds.
"""
import importlib.util
import json
import os
import pathlib
import re
import sys

PROGRESS = re.compile(
    r'有(什么|没有|啥)?进展|进展(怎么样|如何|呢|没|到哪)|进度(怎么样|如何|呢|到哪)|'
    r'到哪(了|一步)|做到哪|做了多少|做完了?吗|计划(呢|怎么样|如何|到哪)|'
    r'卡在哪|卡住了吗|在做吗|有没有在做|(现在|目前|最近)怎么样了?|'
    r'^\s*怎么样了?\s*[？?！!。]?\s*$')
BRIEF = re.compile(r'#brief\?')


def load_card():
    spec = importlib.util.spec_from_file_location('seat_card', pathlib.Path(__file__).with_name('seat-card.py'))
    card = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(card)
    return card


def user_text(entry):
    """The words a person typed in a transcript entry, or None for tool results and meta entries."""
    if entry.get('type') != 'user' or entry.get('isMeta'):
        return None
    c = (entry.get('message') or {}).get('content')
    if isinstance(c, str):
        return c
    if isinstance(c, list) and not any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in c):
        return ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
    return None


def last_turn(path):
    """(prompt, reply text) of the last finished turn in the transcript, or (None, '')."""
    prompt, reply = None, []
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                t = user_text(e)
                if t is not None:
                    prompt, reply = t, []
                elif e.get('type') == 'assistant':
                    for x in (e.get('message') or {}).get('content') or []:
                        if isinstance(x, dict) and x.get('type') == 'text':
                            reply.append(x.get('text', ''))
    except OSError:
        return None, ''
    return prompt, '\n'.join(reply)


def asks_progress(text):
    return bool(text) and bool(PROGRESS.search(text))


def hint_line(seat_id):
    line = seat_id or '<自己的席位>'
    return ('这是在问进展：照 progress-blocks 答。拼 https://ops.bifrost.lan/#brief?b=line-plan&line=' + line +
            '（别的线、CI、等 Owner 的换对应的块），用浏览器打开并切到用户眼前，对话里一行指路。'
            '计划进展再照抄 get_ledger 的整组数（交付几条/共几条、百分比、left_ids），整条线和整个目标都给，不按轮挑、'
            '不说「清了」「快结束了」；自己的判断另起一段，开头写「我的判断：」。')


def main():
    try:
        payload = json.loads(sys.stdin.read() or '{}')
    except ValueError:
        return
    sid = os.environ.get('CLAUDE_CODE_HOST_SESSION_ID', '')
    try:
        card = load_card()
    except Exception:
        card = None
    prev_prompt, prev_reply = last_turn(payload.get('transcript_path') or '')
    if card and sid and asks_progress(prev_prompt):
        card.record_hint('progress-reply-brief' if BRIEF.search(prev_reply) else 'progress-reply-no-brief', sid)
    if not asks_progress(payload.get('prompt') or ''):
        return
    seat = None
    if card and sid:
        try:
            seat = card.seat_for(sid)
        except Exception:
            seat = None
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit',
                                             'additionalContext': hint_line(seat or '')}},
                     ensure_ascii=False))
    if card and sid:
        card.record_hint('progress-asked', sid)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        pass
