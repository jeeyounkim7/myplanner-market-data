# MyPlanner 주식 일정 데이터

MyPlanner 앱의 **📈 주식 일정**(FOMC, 한국은행 금리 결정, 미국 CPI·고용보고서)에 쓰는 날짜 파일입니다.

- `data/market.json`: 앱이 읽는 파일
- `scripts/update.py`: 공식 사이트에서 날짜를 읽어 파일을 고치는 프로그램
- `.github/workflows/update.yml`: 매달 1일 오전 9시(한국시간)에 자동 실행

읽기에 실패하면 예전 날짜는 그대로 두고, GitHub가 실패 알림 메일을 보냅니다.
옵션 만기일·네 마녀의 날·연말 휴장·대주주 판정일·MSCI 변경일·해외주식 양도세는 앱이 규칙으로 직접 계산합니다.

## 한줄뉴스 (data/news.json)
- `scripts/news.py`가 NAVER API HUB 뉴스 검색으로 경제·사회·부동산·생활 뉴스를 모아요.
- 같은 사건 기사는 하나로 묶고 `n`(외 N건)을 남겨요. 제목·언론사·시간·링크만 저장해요.
- `.github/workflows/news.yml`이 하루 3번(한국시간 7:40, 11:40, 17:40) 돌아요.
- 키는 저장소 Secrets의 `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`에 있어요.
