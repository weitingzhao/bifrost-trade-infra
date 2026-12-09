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
  The same turn also says what it reached for first: a block ('progress-read-block-first': get_brief,
  get_ui_blocks or a #brief page) or the repositories ('progress-read-scan-first': Grep, Glob, Read, or a
  shell grep/rg/find/git log), the hit rate of the Brief spec (BRIEF-SPEC.md 1a, used; ledger
  sdk-widget-shell/I4): an agent that knows a block reads it before scanning code. Neither, nothing is recorded.
  The last such turn of a session is not measured. A prompt with no reply yet (the
  one being submitted, when the host has already written it) is not a turn.
  Opening the page counts as naming it (a browser tool's URL with #brief?), and a
  turn that loaded the skill also records 'progress-reply-skill'.

A question about CI (CI_ASK: a short prompt naming CI, 流水线 or 成功率 beside a question word) is only counted:
'ci-asked', and for the turn before 'ci-reply-brief' or 'ci-reply-no-brief', judged as a progress reply is. It adds
no line to the prompt and changes no progress record; a prompt that is both is counted as both
(m_01M9DXP87N52FRWJDPMV6GH8MG).

On 2026-12-07 the line had been given 26 times in a week and the skill was loaded
0 times (skill_calls); over every session's transcripts of the 8 days before, 27 of
346 progress questions got a page and 3 loaded the skill. The line was a paragraph
of how-to that a reply could take or leave, so it now asks for one thing first: load
the skill (8-6-station-brief, the plan page's Served-by row).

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
CI_ASK = re.compile(
    r'(?:(?<![A-Za-z])CI(?:\s*/\s*CD|CD)?(?![A-Za-z])|流水线|成功率)[^，。！？,!?\n]{0,20}'
    r'(?:怎么样|如何|有什么(?:特别|问题|异常)|有没有(?:问题|异常)|好不好|哪里失败|失败在哪|为什么(?:失败|慢|红)|趋势|多久|多少)')
CI_ASK_MAX = 80
BRIEF = re.compile(r'#brief\?')
BLOCK_TOOLS = ('get_brief', 'get_ui_blocks')
SCAN_TOOLS = ('Grep', 'Glob', 'Read')
SCAN_SHELL = re.compile(r'(^|[\s|;&(])(grep|rg|find|ag)\s|git\s+(-C\s+\S+\s+)?(grep|log|show)\b')
REMINDER = re.compile(r'<system-reminder>.*?</system-reminder>', re.S)
SKILL = 'progress-blocks'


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
    if isinstance(c, list) and not any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in c):
        c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
    # The host's <system-reminder> blocks ride in the person's entry; they are not what was asked.
    return REMINDER.sub('', c).strip() if isinstance(c, str) else None


def last_turn(path):
    """(prompt, reply, loaded the skill, read first) of the last turn that has a reply, or (None, '', False, None).

    The reply is the turn's text and the URLs its tools opened (a page opened in the browser is a page shown).
    Read first is 'block' or 'scan', whichever the turn's tools reached for first, or None.
    """
    done, cur = (None, '', False, None), None
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                t = user_text(e)
                if t is not None:
                    if cur and cur[3]:
                        done = (cur[0], '\n'.join(cur[1]), cur[2], cur[4])
                    cur = [t, [], False, False, None]
                elif e.get('type') == 'assistant' and cur:
                    for x in (e.get('message') or {}).get('content') or []:
                        if not isinstance(x, dict):
                            continue
                        if x.get('type') == 'text':
                            cur[1].append(x.get('text', ''))
                            cur[3] = True
                        elif x.get('type') == 'tool_use':
                            cur[3] = True
                            inp = x.get('input') or {}
                            if x.get('name') == 'Skill' and SKILL in str(inp.get('skill', '')):
                                cur[2] = True
                            if isinstance(inp.get('url'), str):
                                cur[1].append(inp['url'])
                            if cur[4] is None:
                                cur[4] = read_kind(x.get('name') or '', inp)
    except OSError:
        return None, '', False, None
    if cur and cur[3]:
        done = (cur[0], '\n'.join(cur[1]), cur[2], cur[4])
    return done


def read_kind(name, inp):
    """'block' when a tool call reads a block, 'scan' when it reads the repositories, else None."""
    if name.endswith(BLOCK_TOOLS) or BRIEF.search(str(inp.get('url') or '')):
        return 'block'
    if name in SCAN_TOOLS or (name == 'Bash' and SCAN_SHELL.search(str(inp.get('command') or ''))):
        return 'scan'
    return None


def asks_progress(text):
    return bool(text) and bool(PROGRESS.search(text))


def asks_ci(text):
    t = (text or '').strip()
    return len(t) <= CI_ASK_MAX and bool(CI_ASK.search(t))


def hint_line(seat_id):
    line = seat_id or '<自己的席位>'
    return ('这是在问进展。先用 Skill 工具加载 ' + SKILL + '，照它答：打开 https://ops.bifrost.lan/#brief?b=line-plan&line=' + line +
            '（问别的线、CI、等 Owner 的，换它说的块），切到用户眼前，对话里一行指路，不写段落。')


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
    prev_prompt, prev_reply, prev_skill, prev_first = last_turn(payload.get('transcript_path') or '')
    if card and sid and asks_progress(prev_prompt):
        card.record_hint('progress-reply-brief' if BRIEF.search(prev_reply) else 'progress-reply-no-brief', sid)
        if prev_skill:
            card.record_hint('progress-reply-skill', sid)
        if prev_first:
            card.record_hint('progress-read-block-first' if prev_first == 'block' else 'progress-read-scan-first', sid)
    if card and sid and asks_ci(prev_prompt):
        card.record_hint('ci-reply-brief' if BRIEF.search(prev_reply) else 'ci-reply-no-brief', sid)
    if card and sid and asks_ci(payload.get('prompt')):
        card.record_hint('ci-asked', sid)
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
