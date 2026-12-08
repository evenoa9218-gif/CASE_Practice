# 박승수 책 — 다시 세운 답안을 **확정 본문(지금 사이트 데이터)**에 맞추는 표 park_sealfix.py 를 만든다.
#
#   python park_seal.py            park_sealfix.py 를 새로 쓴다
#
# 왜 있나: 손 교정 표(park_fix · park_bodyfix · park_memofix · park_tabfix)는 「지금 글 → 바른 글」 짝이다.
#   2026-12-07 에 쪽을 처음부터 다시 읽으면서 엮어 둔 글(park_pre.json)이 덮였고, 그 사이 낱말집·아는 판례번호가
#   달라져 글이 조금씩 다르게 읽혔다(「0는」→「C는」, 「m 명의」→「丙 명의」, 판례번호 꼬리 따위). 그래서 교정 79건이
#   자리를 잃었고 전체를 다시 세우면 49사례가 옛 오독으로 돌아갔다. 예전 글은 남아 있지 않다.
#   사이트 데이터의 답안은 286사례 모두 쪽 그림과 대조가 끝난 확정 본문이므로, 그것을 기준으로
#     RETIRED — 자리를 잃은 교정(아무 일도 하지 않는다. 경고만 끈다)
#     SEAL    — 다시 세운 글과 확정 본문이 다른 줄 묶음 (세운 줄들 → 확정 줄들)
#   을 적어 둔다. parkbook.hand_fix 가 맨 끝에 SEAL 을 건다.
#
# 이 표를 만든 뒤로는 엮어 둔 글을 저장소(keep\park_pre.json)에 묶어 두므로 다시 어긋날 일이 없다.
# 새 교정이 SEAL 의 줄과 겹치면 parkbook 이 「맞춤 교정 자리가 0곳」이라고 알린다 — 그때는 SEAL 의 바른 줄을 고친다.
# ⚠ 본문을 일부러 고친 뒤(--write 전)에 이 스크립트를 돌리면 그 교정이 SEAL 에 「되돌리기」로 적힌다. 표가 어긋났을 때만,
#   사이트 데이터가 옳다고 확인하고 돌린다.
import difflib, io, json, os, pprint, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], 'all', '--noseal']
sys.path.insert(0, HERE)
import parkbook as P


def hunks(a, b):
    """줄 목록 a(세운 글) → b(확정 본문). 위에서부터 차례로 걸 때 묶음마다 꼭 한 번 나오게 앞뒤 줄을 붙여 넓힌다."""
    ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != 'equal']
    out, cur, shift = [], list(a), 0
    for _, i1, i2, j1, j2 in ops:
        lo, hi, new = i1, i2, list(b[j1:j2])
        while True:
            old = a[lo:hi]
            at = lo + shift                                   # 지금까지 고친 글에서의 자리
            n = sum(1 for k in range(len(cur) - len(old) + 1) if cur[k:k + len(old)] == old) if old else 0
            if old and n == 1 and cur[at:at + len(old)] == old:
                break
            if lo > 0 and (hi >= len(a) or (i1 - lo) <= (hi - i2)):
                lo -= 1
                new.insert(0, a[lo])
            elif hi < len(a):
                new.append(a[hi])
                hi += 1
            else:
                raise SystemExit('묶음을 하나로 못 가름')
        cur[at:at + len(old)] = new
        shift += len(new) - len(old)
        out.append((tuple(old), tuple(new)))
    assert cur == list(b)
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    PRE = json.load(io.open(P.PRE_F, encoding='utf-8'))
    seal, n = {}, 0
    for k in sorted(PRE, key=int):
        no = int(k)
        d = json.load(io.open(os.path.join(P.DATA, '민사법_박승수_%03d_사례.json' % no), encoding='utf-8'))
        want = next(a for a in d['casebookAnswers'] if a.get('author') == '박승수')['answerText']
        got = P.hand_fix(no, PRE[k])
        if got != want:
            seal[no] = hunks(got.split('\n'), want.split('\n'))
            n += len(seal[no])
    retired = {}
    for table, no, key, _ in P.MISS:
        retired.setdefault(table, {}).setdefault(no, [])
        if key not in retired[table][no]:
            retired[table][no].append(key)
    lost = {m[3] for m in P.MISS}
    other = [w for w in P.WARN if w not in lost]
    body = ('# park_seal.py 가 만든 표 — 손으로 고칠 때는 SEAL 의 바른 줄(둘째 칸)만. 까닭은 park_seal.py 머리말.\n'
            '#   RETIRED: {표: {사례: [자리를 잃은 교정의 「지금 글」]}}   표 = FIX(park_fix·park_bodyfix.BODY) · MEMO · TAB · RANGE · ALL\n'
            '#   SEAL: {사례: [(세운 줄들, 확정 줄들)]}   — %d사례 %d묶음\n' % (len(seal), n)
            + 'RETIRED = ' + pprint.pformat(retired, width=160, sort_dicts=True) + '\n\n'
            + 'SEAL = ' + pprint.pformat(seal, width=160, sort_dicts=True) + '\n')
    io.open(os.path.join(HERE, 'park_sealfix.py'), 'w', encoding='utf-8', newline='\n').write(body)
    print('자리를 잃은 교정 %d건 · 맞춤 %d사례 %d묶음' % (sum(len(v) for t in retired.values() for v in t.values()), len(seal), n))
    if other:
        print('그 밖의 경고 %d건' % len(other))
        for w in other:
            print('  ⚠', w)


if __name__ == '__main__':
    main()
