#!/usr/bin/env python3
# not-a-wall: 提示文字表，只被写时提醒和开工卡读，不拦
# lands: LAW-2.2 kind: prompt
# lands: LAW-2.5 kind: prompt
# lands: LAW-2.7 kind: prompt
# lands: LAW-9.5 kind: prompt
# lands: LAW-17.3 kind: prompt
# lands: LAW-17.5 kind: prompt
# lands: CORE-1.6 kind: prompt
# lands: LAW-2.4 kind: prompt
# lands: LAW-2.6 kind: prompt
# lands: LAW-3.1 kind: prompt
# lands: LAW-3.2 kind: prompt
# lands: LAW-5.1 kind: prompt
# lands: LAW-5.2 kind: prompt
# lands: LAW-5.4 kind: prompt
# lands: LAW-5.5 kind: prompt
# lands: LAW-5.6 kind: prompt
# lands: LAW-7.1 kind: prompt
# lands: LAW-7.2 kind: prompt
# lands: LAW-7.4 kind: prompt
# lands: LAW-9.1 kind: prompt
# lands: LAW-9.7 kind: prompt
# lands: LAW-17.1 kind: prompt
# lands: LAW-5.3 kind: prompt
# lands: LAW-2.1 kind: prompt
# lands: LAW-14.1 kind: prompt
# lands: LAW-14.2 kind: prompt
# lands: LAW-14.3 kind: prompt
# lands: LAW-14.4 kind: prompt
# lands: LAW-19.1 kind: prompt
# lands: LAW-19.3 kind: prompt
"""Prompt texts for the cross-line clauses, in one place (read by owner-words-hint.py and seat-card.py).

Each prompt names its clause ids; the clause text lives in the platform register (get_laws).
Paths are matched as substrings of the absolute file path, so the same table works in the
shared checkout and in a private clone.

"""
import os
import re

# Paths whose change is a change to the referee (checks, gates, landing, release rules, walls).
REFEREE_PARTS = (
    '/scripts/landing/', '/agent-config/release-policy/', '/k8s/cicd/', '/agent-config/scripts/agent-guard/',
    '/agent-config/scripts/code-health/', '/agent-config/walls/', '/api/internal/releasepolicy/',
    '/.tekton/', '/.github/workflows/', '/.gitea/workflows/', '/.husky/',
)
DEP_FILES = ('package.json', 'go.mod', 'pyproject.toml', 'Cargo.toml')
AUTOMODE_PART = '/agent-config/claude/auto-mode/'
TEST_FILE = re.compile(r'(^|/)(test_[^/]+\.py|[^/]+_test\.(go|py)|[^/]+\.(test|spec)\.[jt]sx?)$')
NEW_TEST = re.compile(r'^\s*(def test_|func Test|(it|test)\(\s*[\'"`])', re.M)
ORIGIN = re.compile(r'LAW-\d|ISSUE-\d|CORE-\d|ZONE-\d|TD-\d|W-\d|事故|决定|发现|#\d{2,}|incident|regression', re.I)

REFEREE = ('LAW-2.2 / LAW-17.3 / LAW-17.5：这个文件是裁判（检查、门槛、合入或发布规则）。'
           '新加环节先答三问（防的事真会发生吗、现有的为什么防不住、这一环比做事的人多知道什么），'
           '写明门槛高度和什么时候撤；设、改、升降门槛做成修法票交 Owner，提交说明带「卡：#n」。'
           '例外：前期拿不出数据的门由主人直接降成只记录（提交带「Wall-Change: record-only <墙 id>」），'
           '挂不上现行法的墙、守的对象已不存在的墙由主人直接删，等强的几道并成一道，事后都报审计和 Owner；'
           '只报不拦的探针由主人自己加、改、删（LAW-9 三、LAW-17 六 1），提交带「Wall-Change: probe <检查 id>」；'
           '但探针读数进评分尺子的照改裁判办；把已有拦截改成探针的，'
           '前期拿不出数据的照上面直接降，其余照 LAW-17 五 交 Owner（LAW-9 三、LAW-17 四）。')
DEPS = ('LAW-2.5 / LAW-2.7：改了依赖清单。新依赖写出开源候选为什么行或不行；'
        '新组件写满足准入三条里的哪一条（不加跑不通 / 加一个换掉更多 / 显著提效）。提交说明带「开源候选：」「准入：」。')
TESTS = 'LAW-9.5：新加的测试用例旁边写一句出处（哪天、哪次事故或哪条发现、错在哪），依据写编号。'
AUTOMODE = ('CORE-1.6：auto mode 规则是 Owner 的。只备 payload 并提交在本地，'
            '推送前等他在线程里亲口放行；写进设置走 host 卡。')

def path_hints(path, written):
    """Prompts for one write: [(key, text)]; key dedupes within a session."""
    out = []
    p = path.replace(os.sep, '/')
    if any(part in p for part in REFEREE_PARTS):
        out.append(('referee', REFEREE))
    base = p.rsplit('/', 1)[-1]
    if base in DEP_FILES or re.match(r'requirements[^/]*\.txt$', base):
        out.append(('deps', DEPS))
    if TEST_FILE.search(p) and NEW_TEST.search(written) and not ORIGIN.search(written):
        out.append(('tests:' + p, TESTS))
    if AUTOMODE_PART in p:
        out.append(('automode', AUTOMODE))
    return out

# One line per clause, loaded with the identity card at session start and after compaction.
STARTUP = (
    '跨线的做法（每条线都执行；原文 get_laws）：',
    '  LAW-5.1/5.2：你是自己领域的主人；领域里的事自己判断、自己做、留记录，事后由审计评。',
    '  LAW-5.4/5.6：权限看身份卡；做判断缺的读数、记录、未结的事，向系统要，不靠猜。',
    '  LAW-5.5：自己做还是派临时 Agent，你定。',
    '  LAW-7.1/7.2：一件事整件做到上线，不按工序拆；过程中不设复核，先落地、事后评（收不回的改动可以在落地前设检查）。',
    '  LAW-7.4：发现性能问题就修，优先级抬高；交付全程用时（含等批）也算性能读数。',
    '  LAW-9.1：出了错先问做事的当时缺什么（工具、信息、边界），补上或删掉惹事的东西，不加复核。',
    '  LAW-9.7：先说适用的标准；做不到记成欠账（证据、修法、防线），成本只定先后，不改对错。',
    '  LAW-2.4：简化和清理本身就是回报；被取代的旧东西删掉，不用先证明省了多少。',
    '  LAW-2.6：给别人定的标准自己先守；有实证可以驳回任何人的请求。',
    '  LAW-3.1/3.2：删错了救不回来（缺测试、STG、回退或发后核对）的先补救命的；救得回来的大胆删。',
    '  LAW-17.1：没有天生受保护的文件；满足这次改动的门槛就能改。',
    '  LAW-14.1/14.2：出了问题撤回止损之后，在新版里修完再发；先后只看真实依赖，没依赖的并行，现在能做的现在做。',
    '  LAW-14.3：提问不是改计划，新想法进渠道排队。',
    '  LAW-14.4：从目标往下一层层拆，先外围、先简单、先回报高的；先后看评价体系按回报、依赖、重要和紧急算的（跨线看计划树，线内看台账），不凭拍脑门。',
    '  LAW-19.1/19.3：注释只写是什么、为什么、怎么用、编号、测试出处；改了代码的行为，同一个提交改它的注释。',
)
ASK = ('LAW-5.3 / LAW-2.1：权限内的事不拿「要不要这样做」去问人；'
       '确实要找，写出四样：谁要的、回报（量到的数）、后悔药、现有的为什么不够。')
