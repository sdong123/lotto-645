# 🎱 로또 6/45 — GitHub Pages 버전

Pickle 미니앱(`lotto-app/`)과 별개로, **표준 브라우저에서 그대로 동작하는 독립 버전**입니다.
GitHub 저장소에 올리고 GitHub Pages를 켜면 어느 기기·브라우저에서나 주소 하나로 열 수 있고,
GitHub Actions가 매주 토요일 밤 최신 회차를 `data.js`에 자동으로 채워 줍니다.

## 파일 구성

```
lotto-github-pages/            ← 이 폴더 전체가 저장소 루트가 됩니다
├─ index.html                  앱 화면 (Pickle 전용 '최신 갱신' prompt: 링크 제거, 로고·배경은 내장 그래픽)
├─ data.js                     당첨번호 데이터 (window.LOTTO_DATA = [...]; 최신 회차가 맨 앞)
├─ scripts/
│  └─ update_lotto.py          동행복권 JSON API에서 새 회차를 받아 data.js에 병합 (표준 라이브러리만 사용)
├─ .github/workflows/
│  └─ update-lotto.yml         매주 토요일 21:30(KST) 자동 실행 + 수동 실행(workflow_dispatch)
└─ README.md
```

## GitHub Pages 켜는 방법

1. GitHub에 새 저장소를 만듭니다 (무료 계정은 Pages를 쓰려면 **Public** 저장소여야 합니다).
2. **이 폴더(`lotto-github-pages`)의 안에 있는 파일·폴더를 저장소 루트에 그대로** 올립니다.
   `index.html`, `data.js`, `scripts/`, `.github/`가 저장소 첫 화면(루트)에 바로 보이면 됩니다.
   - 웹에서: 저장소 → **Add file → Upload files**로 `.github` 폴더까지 포함해 끌어다 놓기
   - 또는 터미널에서:
     ```bash
     cd lotto-github-pages
     git init -b main
     git add .
     git commit -m "로또 6/45 GitHub Pages 버전"
     git remote add origin https://github.com/<아이디>/<저장소이름>.git
     git push -u origin main
     ```
3. 저장소 → **Settings → Pages → Build and deployment**
   - **Source**: `Deploy from a branch`
   - **Branch**: `main` / `/ (root)` 선택 → **Save**
4. 1~2분 뒤 아래 주소로 접속합니다.
   `https://<아이디>.github.io/<저장소이름>/`
   (저장소 이름을 `<아이디>.github.io`로 만들었다면 `https://<아이디>.github.io/`)

## 자동 업데이트 (GitHub Actions)

- `.github/workflows/update-lotto.yml`이 **매주 토요일 12:30 UTC = 한국시간 토요일 21:30**에 실행되어
  `python scripts/update_lotto.py`로 새 회차를 받아 `data.js`에 병합합니다.
- `data.js`가 실제로 바뀐 경우에만 커밋·푸시하고, 이미 최신이면 아무것도 하지 않습니다.
- 바로 갱신하고 싶을 때: 저장소 → **Actions** 탭 → **Update Lotto Data** → **Run workflow**.
- GitHub Actions의 예약 실행은 서버 부하에 따라 몇 분~십몇 분 늦게 시작될 수 있습니다.

### 로컬에서 직접 실행해 보기

```bash
cd lotto-github-pages
python3 scripts/update_lotto.py --dry-run   # API 조회·변환만 하고 data.js는 쓰지 않음
python3 scripts/update_lotto.py             # 실제로 data.js 갱신
```

- Python 3.10 이상, 추가 패키지 설치 불필요(표준 라이브러리만 사용).
- `--data 경로`로 다른 `data.js`를 지정할 수 있고, `--delay 1.0`으로 빠진 회차를 연속 조회하는 간격(초)을 조절합니다.
- 동행복권 API가 점검/차단 페이지(HTML)를 돌려주면 JSON이 아니므로 실패로 끝나고 `data.js`는 그대로 둡니다.

## 참고

- 오른쪽 위 **"최신 갱신"** 버튼은 Pickle 앱 전용(`prompt:` 링크)이라 이 버전에서는 제거했습니다.
  대신 위 GitHub Actions가 자동으로 갱신합니다.
- 추첨 결과 발표가 늦거나 동행복권 API가 일시 오류를 내면 그 주 실행은 실패로 표시됩니다.
  다음 주 실행을 기다리거나 **Run workflow**로 다시 돌리면 됩니다.
- **GitHub Actions 실행 환경(러너)의 IP에서 동행복권 API가 차단되는지는 GitHub에서 실제로 한 번 돌려 보기 전까지 확인할 수 없습니다.**
  첫 실행 후 `data.js`가 갱신되는지 확인해 보세요.
- 저장한 번호는 브라우저의 `localStorage`에, 마지막으로 보던 탭은 `sessionStorage`에 저장됩니다. 서버로 전송되지 않으며, 기기·브라우저를 바꾸면 따라가지 않습니다.
- 통계와 추천 번호는 재미·참고용이며 당첨을 보장하지 않습니다.
