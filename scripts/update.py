#!/usr/bin/env python3
"""MyPlanner 주식 일정(FOMC·한국은행·미국 CPI·고용보고서) 자동 업데이트.

공식 사이트에서 날짜를 읽어 data/market.json 을 갱신합니다.
- 어떤 사이트를 못 읽으면 그 항목은 예전 데이터를 그대로 둡니다(틀린 날짜를 올리지 않음).
- 읽은 날짜 수가 너무 적으면(사이트 모양이 바뀐 것으로 보고) 그 항목은 건너뜁니다.
- 하나라도 실패하면 종료 코드 2 → GitHub가 실패 알림 메일을 보냅니다. 성공한 항목은 저장됩니다.
"""
import json, re, sys, html, datetime as dt, urllib.request

OUT = 'data/market.json'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
MON = {m: i + 1 for i, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'])}
MON3 = {k[:3]: v for k, v in MON.items()}


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9,ko;q=0.8'})
    with urllib.request.urlopen(req, timeout=40) as r:
        raw = r.read()
    for enc in ('utf-8', 'euc-kr', 'latin-1'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass


def text(h):
    h = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', h)
    h = re.sub(r'(?s)<[^>]+>', ' ', h)
    return re.sub(r'\s+', ' ', html.unescape(h))


def iso(y, m, d):
    return dt.date(y, m, d).isoformat()


def plus1(s):
    return (dt.date.fromisoformat(s) + dt.timedelta(days=1)).isoformat()


# 연준이 '금리 결정 없이 전략만 논의'한다고 발표한 회의 (미국 날짜, 둘째 날). 출처: federalreserve.gov 2026-11-12 보도자료
NO_DECISION = {'2027-10-27'}


def fomc(src=None):
    """연준 FOMC: 둘째 날(미국 동부 오후 2시) 발표 → 한국은 다음날 새벽. 한국 날짜로 저장."""
    t = text(src or get('https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'))
    out = []
    parts = re.split(r'(\d{4}) FOMC Meetings', t)
    for i in range(1, len(parts) - 1, 2):
        y = int(parts[i]); seg = parts[i + 1]
        for m in re.finditer(r'\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan/Feb|Apr/May|Jul/Aug|Oct/Nov|Nov/Dec)\s+(\d{1,2})\s*-\s*(\d{1,2})\b(?!\s*,\s*\d{4})(?!\*?\s*\((?:unscheduled|notation))', seg, re.I):
            mo, d1, d2 = m.group(1), int(m.group(2)), m.group(3)
            if '/' in mo:
                a, b = mo.lower().split('/')
                mm = MON3[b[:3]] if d2 else MON3[a[:3]]
            else:
                mm = MON[mo.lower()]
            day = int(d2) if d2 else d1
            try:
                us = iso(y, mm, day)
            except ValueError:
                continue
            if us in NO_DECISION:
                out.append({'d': plus1(us), 'k': 'fomc', 'm': f'미국 {us[5:7].lstrip("0")}/{us[8:].lstrip("0")} 전략 회의 (금리 결정 발표 없음)'})
            else:
                out.append({'d': plus1(us), 'k': 'fomc', 'm': f'미국 {us[5:7].lstrip("0")}/{us[8:].lstrip("0")} 오후 2시(동부) 발표 → 한국 새벽'})
    return out


def bls(path, key, label):
    """BLS 표: 'Jan. 13, 2027' 같은 날짜. 한국시간 밤 9:30~10:30 발표."""
    t = text(get('https://www.bls.gov/schedule/news_release/' + path))
    out = []
    for m in re.finditer(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(\d{1,2}),\s+(20\d\d)', t):
        try:
            out.append({'d': iso(int(m.group(3)), MON3[m.group(1)[:3].lower()], int(m.group(2))), 'k': key, 'm': label})
        except ValueError:
            pass
    return out


def bok():
    """한국은행 통화정책방향 결정회의(금리 결정) 일정. 연도별 목록 페이지에서 날짜를 읽음."""
    out = []
    year = dt.date.today().year
    for y in (year, year + 1):
        try:
            t = text(get(f'https://www.bok.or.kr/portal/singl/crncyPolicyDrcMtg/listYear.do?mtgSe=A&menuNo=200755&pYear={y}'))
        except Exception:
            continue
        found = set()
        for m in re.finditer(r'(20\d\d)[.\-년\s]+(\d{1,2})[.\-월\s]+(\d{1,2})', t):
            if int(m.group(1)) == y:
                try:
                    found.add(iso(y, int(m.group(2)), int(m.group(3))))
                except ValueError:
                    pass
        for m in re.finditer(r'(\d{1,2})월\s*(\d{1,2})일', t):
            try:
                found.add(iso(y, int(m.group(1)), int(m.group(2))))
            except ValueError:
                pass
        if 6 <= len(found) <= 10:
            out += [{'d': d, 'k': 'bok', 'm': '오전 10시쯤 발표'} for d in sorted(found)]
    return out


def merge(old, new, key, min_per_year=6):
    """그 해에 날짜를 충분히 읽은 경우에만 그 해의 해당 항목을 새것으로 바꿈."""
    by_year = {}
    for e in new:
        by_year.setdefault(e['d'][:4], []).append(e)
    good = {y for y, es in by_year.items() if len(es) >= min_per_year}
    kept = [e for e in old if not (e['k'] == key and e['d'][:4] in good)]
    added = [e for e in new if e['d'][:4] in good]
    seen, res = set(), []
    for e in kept + added:
        t = (e['d'], e['k'])
        if t not in seen:
            seen.add(t); res.append(e)
    return res, sorted(good)


def main():
    try:
        data = json.load(open(OUT, encoding='utf-8'))
    except Exception:
        data = {'events': []}
    ev = data.get('events', [])
    before = json.dumps(sorted(ev, key=lambda e: (e['d'], e['k'])), ensure_ascii=False)
    fails, report = [], []
    jobs = [('fomc', fomc, 7), ('cpi', lambda: bls('cpi.htm', 'cpi', '한국시간 밤 9:30~10:30 발표'), 10),
            ('nfp', lambda: bls('empsit.htm', 'nfp', '한국시간 밤 9:30~10:30 발표'), 10), ('bok', bok, 6)]
    for key, fn, mn in jobs:
        try:
            got = fn()
            ev, years = merge(ev, got, key, mn)
            if not years:
                raise RuntimeError(f'읽은 날짜가 너무 적음 ({len(got)}개) - 사이트 모양이 바뀐 듯')
            report.append(f'{key}: OK {years}')
        except Exception as e:
            # 이미 필요한 해의 일정이 들어 있으면 이번 달 실패는 경고만 (다음 달에 다시 시도)
            today = dt.date.today()
            need = [today.year + 1] if today.month >= 11 else [today.year]
            have = {int(x['d'][:4]) for x in ev if x['k'] == key}
            if all(y in have for y in need):
                report.append(f'{key}: 이번엔 못 읽음({e}) - 필요한 {need}년 일정은 이미 있어서 괜찮음')
            else:
                fails.append(f'{key}: {e} (없는 해: {[y for y in need if y not in have]})')
    today = dt.date.today()
    ev = [e for e in ev if e['d'] >= f'{today.year - 1}-01-01']
    ev.sort(key=lambda e: (e['d'], e['k']))
    after = json.dumps(ev, ensure_ascii=False)
    old_set = {(e['d'], e['k']) for e in json.loads(before)}
    new_set = {(e['d'], e['k']) for e in ev}
    names = {'fomc': 'FOMC', 'bok': '한국은행 금리', 'cpi': '미국 CPI', 'nfp': '미국 고용'}
    lines = [f"+ 추가: {d} {names.get(k, k)}" for d, k in sorted(new_set - old_set) if d >= today.isoformat()]
    lines += [f"- 삭제: {d} {names.get(k, k)}" for d, k in sorted(old_set - new_set) if d >= today.isoformat()]
    open('changes.txt', 'w', encoding='utf-8').write('\n'.join(lines))
    data['events'] = ev
    data['checked'] = today.isoformat()
    if after != before:
        data['updated'] = today.isoformat()
    data['years'] = sorted({int(e['d'][:4]) for e in ev})
    json.dump(data, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n'.join(report))
    if fails:
        print('실패:\n' + '\n'.join(fails), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
