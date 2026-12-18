#!/usr/bin/env python3
"""한줄뉴스: NAVER API HUB 뉴스 검색으로 분야별 주요 뉴스를 모아 data/news.json에 저장한다.

- 같은 사건 기사는 하나로 묶고, 묶인 기사 수를 n(외 N건)으로 남긴다.
- 대표 기사: 가장 먼저 보도된 기사 → 주요 언론사 → 더 구체적인(긴) 제목.
- 순서: 묶인 기사 수가 많을수록, 최신일수록 위.
- 제목·언론사·시간·링크만 저장한다(본문·요약 없음).
"""
import html, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
URL = "https://naverapihub.apigw.ntruss.com/search/v1/news"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "news.json")

TABS = {
    "경제·국내": ["경제", "증시", "코스피", "환율", "금리", "물가", "기업 실적"],
    "경제·국제": ["뉴욕증시", "미국 연준", "국제유가", "관세", "중국 경제", "일본 경제", "미국 경제", "글로벌 경제"],
    "사회": ["사회", "사건", "사고", "경찰", "검찰", "법원", "화재"],
    "부동산": ["부동산", "아파트", "집값", "전세", "분양", "청약"],
    "생활": ["생활", "날씨", "건강", "여행", "소비자", "교통"],
}
PER_TAB = 30
FOREIGN = re.compile(r"美|中|日|英|獨|뉴욕|나스닥|다우|S&P|연준|파월|일본|중국|미국|유럽|ECB|엔화|위안|대만|홍콩|베트남|인도|영국|독일|프랑스")
DOMESTIC = re.compile(r"코스피|코스닥|국내|한국|한은|원화|원·달러|원/달러|정부|서울")
HOURS = 24

OUTLETS = {
    "yna.co.kr": "연합뉴스", "yonhapnewstv.co.kr": "연합뉴스TV", "newsis.com": "뉴시스", "news1.kr": "뉴스1",
    "chosun.com": "조선일보", "joongang.co.kr": "중앙일보", "donga.com": "동아일보", "hani.co.kr": "한겨레",
    "khan.co.kr": "경향신문", "hankookilbo.com": "한국일보", "kmib.co.kr": "국민일보", "seoul.co.kr": "서울신문",
    "segye.com": "세계일보", "munhwa.com": "문화일보", "hankyung.com": "한국경제", "mk.co.kr": "매일경제",
    "sedaily.com": "서울경제", "edaily.co.kr": "이데일리", "mt.co.kr": "머니투데이", "fnnews.com": "파이낸셜뉴스",
    "asiae.co.kr": "아시아경제", "heraldcorp.com": "헤럴드경제", "biz.chosun.com": "조선비즈", "chosunbiz.com": "조선비즈",
    "etoday.co.kr": "이투데이", "news.kbs.co.kr": "KBS", "kbs.co.kr": "KBS", "imnews.imbc.com": "MBC",
    "mbc.co.kr": "MBC", "news.sbs.co.kr": "SBS", "sbs.co.kr": "SBS", "ytn.co.kr": "YTN", "jtbc.co.kr": "JTBC",
    "news.jtbc.co.kr": "JTBC", "mbn.co.kr": "MBN", "tvchosun.com": "TV조선", "ichannela.com": "채널A",
    "nocutnews.co.kr": "노컷뉴스", "ohmynews.com": "오마이뉴스", "pressian.com": "프레시안", "zdnet.co.kr": "지디넷코리아",
    "etnews.com": "전자신문", "dt.co.kr": "디지털타임스", "ajunews.com": "아주경제", "inews24.com": "아이뉴스24",
    "newspim.com": "뉴스핌", "bizwatch.co.kr": "비즈워치", "joseilbo.com": "조세일보", "kukinews.com": "쿠키뉴스",
    "nownews.seoul.co.kr": "나우뉴스", "dailian.co.kr": "데일리안", "mediatoday.co.kr": "미디어오늘",
    "koreaherald.com": "코리아헤럴드", "koreatimes.co.kr": "코리아타임스", "sisajournal.com": "시사저널",
    "hankyung.com/economy": "한국경제", "kyeongin.com": "경인일보", "busan.com": "부산일보", "kookje.co.kr": "국제신문",
    "hankooki.com": "한국일보", "viva100.com": "브릿지경제", "newsmap.co.kr": "뉴스맵", "cnbnews.com": "CNB뉴스",
    "spochoo.com": "스포츠춘추", "public25.com": "퍼블릭뉴스", "newslock.co.kr": "뉴스락", "wikileaks-kr.org": "위키리크스한국",
    "nate.com": "네이트", "sportschosun.com": "스포츠조선", "osen.co.kr": "OSEN", "xportsnews.com": "엑스포츠뉴스",
    "starnewskorea.com": "스타뉴스", "sportalkorea.com": "스포탈코리아", "dailypharm.com": "데일리팜", "medicaltimes.com": "메디칼타임즈",
    "ebn.co.kr": "EBN", "thebell.co.kr": "더벨", "investchosun.com": "인베스트조선", "bloter.net": "블로터", "the-pr.co.kr": "더피알",
    "hellodd.com": "헬로디디", "economist.co.kr": "이코노미스트", "sisain.co.kr": "시사IN", "womaneconomy.co.kr": "여성경제신문",
    "newdaily.co.kr": "뉴데일리", "mediapen.com": "미디어펜", "breaknews.com": "브레이크뉴스", "polinews.co.kr": "폴리뉴스",
    "ksilbo.co.kr": "경상일보", "knnews.co.kr": "경남신문", "joongdo.co.kr": "중도일보", "daejonilbo.com": "대전일보",
    "newsprime.co.kr": "프라임경제", "hansbiz.co.kr": "한스경제", "sejungilbo.com": "세정일보", "job-post.co.kr": "잡포스트",
    "newstomato.com": "뉴스토마토", "dnews.co.kr": "대한경제", "kpinews.kr": "KPI뉴스", "enewstoday.co.kr": "이뉴스투데이",
    "straightnews.co.kr": "스트레이트뉴스", "seoulwire.com": "서울와이어", "ntoday.co.kr": "뉴스투데이", "metroseoul.co.kr": "메트로신문",
    "wowtv.co.kr": "한국경제TV", "sentv.co.kr": "서울경제TV", "mtn.co.kr": "머니투데이방송", "news.mtn.co.kr": "머니투데이방송",
    "ytn.co.kr": "YTN", "obsnews.co.kr": "OBS", "tbs.seoul.kr": "TBS", "kado.net": "강원도민일보", "gukjenews.com": "국제뉴스",
    "imaeil.com": "매일신문", "yeongnam.com": "영남일보", "kwnews.co.kr": "강원일보", "jjan.kr": "전북일보",
}
PRIORITY = ["연합뉴스", "KBS", "MBC", "SBS", "YTN", "JTBC", "뉴시스", "뉴스1", "조선일보", "중앙일보", "동아일보",
            "한겨레", "경향신문", "한국경제", "매일경제", "서울경제", "한국일보", "국민일보", "서울신문", "세계일보"]


def outlet(url):
    host = urllib.parse.urlparse(url).netloc.lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    parts = host.split(".")
    for i in range(len(parts) - 1):
        d = ".".join(parts[i:])
        if d in OUTLETS:
            return OUTLETS[d]
    return parts[-3] if len(parts) >= 3 and parts[-2] in ("co", "or", "ne", "go") else (parts[-2] if len(parts) >= 2 else host)


def clean(t):
    t = re.sub(r"</?b>", "", t)
    return html.unescape(t).replace("\u00a0", " ").strip()


def norm(t):
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)|【[^】]*】|<[^>]*>", " ", t)
    t = re.sub(r"(속보|단독|종합|포토|영상|사진|1보|2보)", " ", t)
    return re.sub(r"[^0-9A-Za-z가-힣]", "", t).lower()


def grams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} or {s}


def similar(a, b):
    if not a or not b:
        return False
    inter = len(a & b)
    return inter / min(len(a), len(b)) >= 0.6 or inter / len(a | b) >= 0.45


def call(q, cid, sec):
    qs = urllib.parse.urlencode({"query": q, "display": 100, "sort": "date"})
    req = urllib.request.Request(f"{URL}?{qs}", headers={
        "X-NCP-APIGW-API-KEY-ID": cid, "X-NCP-APIGW-API-KEY": sec, "User-Agent": "myplanner-news"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r).get("items", [])
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SystemExit(f"인증 실패({e.code}): NAVER_CLIENT_ID / NAVER_CLIENT_SECRET을 확인해 주세요. {e.read()[:200]!r}")
            if i == 2:
                raise
        except Exception:
            if i == 2:
                raise
        time.sleep(2)


def build_tab(words, cid, sec, now, raw=False):
    seen, arts = set(), []
    for w in words:
        for it in call(w, cid, sec):
            try:
                d = parsedate_to_datetime(it["pubDate"]).astimezone(KST)
            except Exception:
                continue
            if now - d > timedelta(hours=HOURS) or d > now + timedelta(minutes=10):
                continue
            o = it.get("originallink") or it.get("link")
            u = it.get("link") if "n.news.naver.com" in (it.get("link") or "") else o
            key = u or o
            if not key or key in seen:
                continue
            seen.add(key)
            t = clean(it.get("title", ""))
            nt = norm(t)
            if len(nt) < 6:
                continue
            arts.append({"t": t, "s": outlet(o), "u": u, "d": d, "g": grams(nt)})
        time.sleep(0.2)
    # 묶기: 이른 기사부터 넣어서, 비슷한 제목은 같은 묶음으로
    arts.sort(key=lambda a: a["d"])
    groups = []
    for a in arts:
        for g in groups:
            if any(similar(a["g"], b["g"]) for b in g[:8]):
                g.append(a)
                break
        else:
            groups.append([a])

    def rep(g):
        first = g[0]["d"]
        # 먼저 보도된 쪽(30분 안)에서, 이름이 알려진 언론사 → 주요 언론사 → 더 이른 기사 → 더 구체적인 제목
        cands = [a for a in g if a["d"] - first <= timedelta(minutes=30)]
        return min(cands, key=lambda a: (a["s"] not in OUTLETS.values(),
                                         PRIORITY.index(a["s"]) if a["s"] in PRIORITY else 99, a["d"], -len(a["t"])))

    out = []
    for g in groups:
        r = rep(g)
        latest = max(a["d"] for a in g)
        age = (now - latest).total_seconds() / 3600
        outlets = len({a["s"] for a in g})
        known = len({a["s"] for a in g if a["s"] in OUTLETS.values()})
        score = outlets * 2 + known * 2 + len(g) - age * 0.6
        out.append((score, {"t": r["t"], "s": r["s"], "u": r["u"], "d": r["d"].strftime("%Y-%m-%dT%H:%M"),
                            "n": len(g) - 1}))
    out.sort(key=lambda x: -x[0])
    if raw:
        return out
    return [x[1] for x in out[:PER_TAB]]


def main():
    cid, sec = os.environ.get("NAVER_CLIENT_ID", "").strip(), os.environ.get("NAVER_CLIENT_SECRET", "").strip()
    if not cid or not sec:
        raise SystemExit("NAVER_CLIENT_ID / NAVER_CLIENT_SECRET이 비어 있어요.")
    now = datetime.now(KST)
    tabs = {}
    rawd = {}
    for name, words in TABS.items():
        rawd[name] = build_tab(words, cid, sec, now, raw=True)
        if name == "경제·국내":   # 해외 소식이 국내에 섞이지 않게 (코스피·한국 등 국내 단어가 있으면 남김)
            rawd[name] = [x for x in rawd[name] if not (FOREIGN.search(x[1]["t"]) and not DOMESTIC.search(x[1]["t"]))]
        tabs[name] = [x[1] for x in rawd[name][:PER_TAB]]
        print(name, len(tabs[name]), file=sys.stderr)
    # 경제(종합): 국내와 국제를 점수 순으로 섞는다. 국제는 국내보다 기사 수가 적어 점수를 조금 올려준다.
    mix, seen = [], set()
    for sc, it in sorted(rawd["경제·국내"] + [(sc + 2, it) for sc, it in rawd["경제·국제"]], key=lambda x: -x[0]):
        k = norm(it["t"])[:20]
        if it["u"] in seen or k in seen:
            continue
        seen.add(it["u"]); seen.add(k)
        mix.append(it)
    tabs["경제"] = mix[:PER_TAB]
    if sum(len(v) for v in tabs.values()) < 20:
        raise SystemExit("뉴스를 거의 못 가져왔어요. 예전 파일을 그대로 둡니다.")
    data = {"updated": now.strftime("%Y-%m-%dT%H:%M"), "tabs": tabs}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
