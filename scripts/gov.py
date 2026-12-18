#!/usr/bin/env python3
"""정부지원: 보조금24 · 기업마당 · K-Startup 지원사업을 모아 data/gov.json에 저장한다.

- 보조금24(행정안전부 대한민국 공공서비스(혜택) 정보), K-Startup: DATA_GO_KEY
- 기업마당 지원사업정보 API: BIZINFO_KEY
- 마감일이 지난 사업은 30일까지 남기고(앱에서 '마감' 표시), 그 뒤에 뺀다. 보조금24의 '상시' 사업은 개인·소상공인 대상 중 조회수 많은 순으로만 남긴다.
- 한 곳이 실패하면 그 곳은 지난번에 받은 목록을 그대로 쓴다. 모두 실패하면 오류로 끝낸다.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "gov.json")
UA = {"User-Agent": "Mozilla/5.0 (MyPlanner gov data)"}
TODAY = datetime.now(KST).date()
ALWAYS_MAX = 250      # 보조금24 상시 사업 최대 개수
CATS = ["청년", "출산·육아", "주거", "소상공인·창업", "노인", "생활"]
KW = [
    ("출산·육아", ["임신", "출산", "산모", "신생아", "영유아", "육아", "보육", "아동", "다자녀", "어린이집", "난임"]),
    ("노인", ["노인", "어르신", "고령", "경로", "노년", "65세", "장기요양"]),
    ("청년", ["청년", "대학생", "청소년", "사회초년"]),
    ("주거", ["주거", "주택", "전세", "월세", "임대", "집수리", "이사", "주거급여"]),
    ("소상공인·창업", ["소상공인", "자영업", "창업", "중소기업", "스타트업", "사업화", "수출", "판로", "점포", "전통시장"]),
]


def mask(s):
    return re.sub(r"(serviceKey|crtfcKey)=[^&\s)\"']+", r"\1=***", str(s))


def get_json(url, params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(url + "?" + q, headers=UA)
    last = None
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(mask(f"{url}: {last}"))


def clean(s, n=0):
    s = re.sub(r"<[^>]+>", " ", str(s or ""))
    s = re.sub(r"&nbsp;|&amp;", " ", s)
    s = " ".join(s.split())
    return (s[: n - 1] + "…") if n and len(s) > n else s


DATE_RE = re.compile(r"(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})|(20\d{2})(\d{2})(\d{2})")


def deadline(text):
    """기간 글자에서 마지막 날짜를 마감일로 본다. 없으면 ''."""
    best = ""
    for m in DATE_RE.finditer(str(text or "")):
        y, mo, d = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(4), m.group(5), m.group(6))
        try:
            best = datetime(int(y), int(mo), int(d)).date().isoformat()
        except ValueError:
            pass
    return best


def category(title, text, default=""):
    for c, words in KW:
        if any(w in title for w in words):
            return c
    if default:
        return default
    for c, words in KW:
        if any(w in text for w in words):
            return c
    return "생활"


KEEP_DAYS = 30   # 마감 후 30일까지는 '마감' 표시로 남겨둔다
CUT = (TODAY - timedelta(days=KEEP_DAYS)).isoformat()


def alive(d):
    return not d or d >= CUT


def fetch_bizinfo():
    key = os.getenv("BIZINFO_KEY")
    if not key:
        raise RuntimeError("BIZINFO_KEY 없음")
    js = get_json("https://www.bizinfo.go.kr/uss/rss/bizinfoApi.do",
                  {"crtfcKey": key, "dataType": "json", "searchCnt": 300})
    out = []
    for it in js.get("jsonArray", []):
        url = it.get("pblancUrl", "") or ""
        if url.startswith("/"):
            url = "https://www.bizinfo.go.kr" + url
        per = clean(it.get("reqstBeginEndDe"))
        d = deadline(per)
        if not alive(d):
            continue
        t = clean(it.get("pblancNm"))
        out.append({"i": "biz:" + str(it.get("pblancId") or url), "s": "기업마당", "t": t,
                    "o": clean(it.get("jrsdInsttNm")), "c": category(t, "", "소상공인·창업"),
                    "d": d, "p": clean(per, 40), "m": clean(it.get("bsnsSumryCn"), 140), "u": url})
    return out


def fetch_kstartup():
    key = os.getenv("DATA_GO_KEY")
    if not key:
        raise RuntimeError("DATA_GO_KEY 없음")
    js = get_json("https://apis.data.go.kr/B552735/kisedKstartupService02/getAnnouncementInformation02",
                  {"serviceKey": key, "returnType": "json", "page": 1, "perPage": 300})
    out = []
    for it in js.get("data", []):
        t = clean(it.get("biz_pbanc_nm"))
        end = str(it.get("pbanc_rcpt_end_dt") or "")
        d = deadline(end)
        if not alive(d):
            continue
        beg = str(it.get("pbanc_rcpt_bgng_dt") or "")
        out.append({"i": "kst:" + str(it.get("pbanc_sn") or t), "s": "K-Startup", "t": t,
                    "o": clean(it.get("pbanc_ntrp_nm")), "c": category(t, "", "소상공인·창업"),
                    "d": d, "p": clean(f"{beg} ~ {end}" if beg or end else "", 40),
                    "m": clean(it.get("pbanc_ctnt"), 140),
                    "u": it.get("detl_pg_url") or "https://www.k-startup.go.kr"})
    return out


def fetch_bojo24():
    key = os.getenv("DATA_GO_KEY")
    if not key:
        raise RuntimeError("DATA_GO_KEY 없음")
    rows, per = [], 500
    for page in range(1, 31):
        js = get_json("https://api.odcloud.kr/api/gov24/v3/serviceList",
                      {"serviceKey": key, "page": page, "perPage": per, "returnType": "JSON"})
        b = js.get("data", []) or []
        rows += b
        tot = js.get("totalCount")
        if len(b) < per or (tot and len(rows) >= int(tot)):
            break
        time.sleep(1)
    if not rows:
        raise RuntimeError("보조금24 결과 0건")
    dated, always = [], []
    for it in rows:
        sid = it.get("서비스ID")
        t = clean(it.get("서비스명"))
        per_t = clean(it.get("신청기한"))
        who = str(it.get("사용자구분") or "")
        text = " ".join(str(it.get(k) or "") for k in ("서비스목적요약", "지원대상", "서비스분야"))
        x = {"i": "g24:" + str(sid or t), "s": "보조금24", "t": t, "o": clean(it.get("소관기관명")),
             "c": category(t, text), "d": "", "p": clean(per_t, 40),
             "m": clean(it.get("서비스목적요약") or it.get("지원내용"), 140),
             "u": it.get("상세조회URL") or f"https://www.gov.kr/portal/rcvfvrSvc/dtlEx/{sid}"}
        d = deadline(per_t)
        if d:
            if CUT <= d <= (TODAY + timedelta(days=400)).isoformat():
                x["d"] = d
                dated.append(x)
            continue
        if who and not re.search(r"개인|가구|소상공인", who):
            continue
        try:
            v = int(it.get("조회수") or 0)
        except (TypeError, ValueError):
            v = 0
        always.append((v, x))
    always.sort(key=lambda a: -a[0])
    return dated + [x for _, x in always[:ALWAYS_MAX]]


def main():
    old = {}
    try:
        with open(OUT, encoding="utf-8") as f:
            for x in json.load(f).get("items", []):
                old.setdefault(x.get("s"), []).append(x)
    except Exception:
        pass
    items, errs, ok = [], [], 0
    for name, fn in (("보조금24", fetch_bojo24), ("기업마당", fetch_bizinfo), ("K-Startup", fetch_kstartup)):
        try:
            got = fn()
            ok += 1
            print(f"{name}: {len(got)}건")
        except Exception as e:
            got = [x for x in old.get(name, []) if alive(x.get("d"))]
            errs.append(name)
            print(f"{name} 실패, 지난 목록 {len(got)}건 사용: {mask(e)}"[:400], file=sys.stderr)
        items += got
    for name, lst in old.items():   # 목록에서 빠졌어도 마감 후 30일 안이면 남긴다
        ids = {x["i"] for x in items}
        items += [x for x in lst if x.get("d") and x["d"] < TODAY.isoformat() and alive(x["d"]) and x["i"] not in ids]
    if not ok:
        print("모든 곳에서 가져오지 못했어요", file=sys.stderr)
        sys.exit(1)
    seen, uniq = set(), []
    for x in items:
        k = re.sub(r"\s", "", x["t"])
        if x["i"] in seen or k in seen:
            continue
        seen.add(x["i"]); seen.add(k)
        uniq.append(x)
    t0 = TODAY.isoformat()
    uniq.sort(key=lambda x: (2 if x["d"] and x["d"] < t0 else 1 if not x["d"] else 0,
                             x["d"] if not x["d"] or x["d"] >= t0 else "~" + str(99999999 - int(x["d"].replace("-", ""))), x["t"]))
    data = {"v": 1, "updated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M"), "cats": CATS,
            "items": uniq, "errors": errs}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"저장: {len(uniq)}건")


if __name__ == "__main__":
    main()
