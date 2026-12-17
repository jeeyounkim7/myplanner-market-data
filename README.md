# MyPlanner 주식 일정 데이터

MyPlanner 앱의 **📈 주식 일정**(FOMC, 한국은행 금리 결정, 미국 CPI·고용보고서)에 쓰는 날짜 파일입니다.

- `data/market.json`: 앱이 읽는 파일
- `scripts/update.py`: 공식 사이트에서 날짜를 읽어 파일을 고치는 프로그램
- `.github/workflows/update.yml`: 매달 1일 오전 9시(한국시간)에 자동 실행

읽기에 실패하면 예전 날짜는 그대로 두고, GitHub가 실패 알림 메일을 보냅니다.
옵션 만기일·네 마녀의 날·연말 휴장·대주주 판정일·MSCI 변경일·해외주식 양도세는 앱이 규칙으로 직접 계산합니다.
