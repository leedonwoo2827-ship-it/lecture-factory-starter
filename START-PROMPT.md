# 스타트 프롬프트

빈칸(< >)만 채워 Claude Code 첫 메시지로 붙여 넣으세요.

```
https://github.com/leedonwoo2827-ship-it/lecture-factory-starter 를 이 폴더에 받아서(git clone) 「○○ 공장」의 뼈대로 쓴다.
먼저 README.md 와 config/ 를 끝까지 읽고, run.bat 으로 dry-run 이 도는지 확인한다.
이 뼈대는 예시다 — 기존 앱은 고치지 않고 부르기만 하는 관제 층으로, 내 일에 맞게 바꾼다.

1단계(오늘): 돈 안 드는 dry-run. 실제 앱 대신 가짜 진행으로 흐름만 돈다.
- 목적과 날짜: <누구에게 · 언제 보여 줄지>
- 만들 것과 순서: <품목 목록 · 실제로 하던 순서 그대로> → config/courses.json
- 조직: 대표(나) → 공장장 → 실장 · 작업자. 내가 결재할 것은 <몇 가지>만. → config/org.toml · permissions.toml
- 실(작업장): <접수 → … → 출고>. 실마다 부를 기존 앱 명령을 표로. → config/routes.toml · commands.toml · apps.toml
- 내 기존 앱: <폴더 경로 · 켜는 bat · 자주 쓰는 명령>
- 화면: 그대로 쓰되 실 이름 · 직원을 내 것으로.
- run.bat(내 PC, 조작 가능) · lan.bat(사내망, 보기 전용).
- 지킬 것: 기존 레포는 읽기만 · 삭제/이동/업로드/커밋은 내가 말할 때만 · bat은 ASCII.
- 답: 한국어, 결론만, 갈림길마다 추천 하나와 이유.

2단계(다음): 품목 하나를 골라 실마다 실제 명령을 하나씩 붙이고(commands.toml 의 real = true), 위험한 명령은 결재 줄로 보낸다.
```
