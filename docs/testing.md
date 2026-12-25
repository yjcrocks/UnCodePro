# 빌드와 검증

## 한 번에 실행하기

[uv](https://docs.astral.sh/uv/)를 설치한 뒤 저장소 최상위 폴더에서 다음 명령을 실행하세요. CI에서는 uv 0.14.0을 사용합니다. Python 버전은 [`.python-version`](../.python-version)에, 의존성 버전은 [`uv.lock`](../uv.lock)에 고정했습니다.

```sh
uv sync --locked
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked pytest -q
uv run --locked python -m uncodepro release --reproducible
```

마지막 명령은 원본을 내려받아 글꼴을 만들고 검증한 다음 배포용 ZIP을 생성합니다. 두 번째 빌드에서는 네트워크를 쓰지 않고 임시 폴더에서 다시 시작합니다. 시간대와 Python 해시 시드를 바꾼 뒤 글꼴 16개, CSS 1개, HTML 2개, ZIP 2개, 체크섬 파일 1개가 처음 만든 파일과 바이트 단위로 일치하는지 확인합니다.

## 단계별 실행

| 명령 | 수행하는 작업 |
| --- | --- |
| `uv run --locked python -m uncodepro fetch` | 원본 네 파일을 내려받아 SHA-256을 확인합니다. |
| `uv run --locked python -m uncodepro build` | TTF와 WOFF2를 만들고 CSS와 한국어 견본 페이지 두 개를 준비합니다. |
| `uv run --locked python -m uncodepro verify` | 두 형식의 글꼴과 웹 파일을 검사합니다. ZIP이 있으면 ZIP도 확인합니다. |
| `uv run --locked python -m uncodepro package` | 기존 글꼴과 웹 파일을 검증한 뒤 ZIP과 체크섬을 새로 만듭니다. |
| `uv run --locked python -m uncodepro release` | 다운로드부터 패키지 검증까지 한 번에 실행합니다. |

- `--output 경로`로 출력 폴더를 바꿀 수 있습니다. 기본값은 `dist/`입니다. 단계별로 실행할 때는 같은 경로를 지정하세요.
- 기본 동시 작업 수는 최대 4개입니다. 메모리가 부족한 환경에서는 `-j 1`을 권합니다. 최댓값은 8입니다.
- `--reproducible`은 `release` 또는 패키지가 갖춰진 상태의 `verify`에 붙입니다.
- `--offline`을 붙이면 이미 저장된 글꼴 원본만 사용합니다. Python과 패키지까지 오프라인으로 실행하려면 환경을 먼저 준비한 뒤 `uv run --offline --locked python -m uncodepro release --offline`을 실행하세요.

다운로드 URL과 SHA-256은 [sources.py](../uncodepro/sources.py)에 있습니다. Source Code Pro 2.042의 Regular와 Bold, Nerd Fonts 3.5.1의 SourceCodePro 압축 파일, 은 글꼴 1.0.2-080608 압축 파일을 사용합니다. 원본은 `.cache/input/`에 보관하며 매번 체크섬을 확인합니다. 값이 다르면 빌드가 중단됩니다. 원본 변경 여부를 확인한 뒤 문제가 있는 파일만 캐시에서 지우고 `fetch`를 다시 실행하세요.

## 무엇을 확인하나요?

| 검사 대상 | 검증 방법 |
| --- | --- |
| 원본 보존 | 영문과 기본 NF 글리프의 ID, 좌표, 힌팅 명령, 폭, OpenType 기능을 원본과 대조합니다. 모든 현대 한글 음절에서 부품과 좌표가 원래 비율을 유지하는지 확인합니다. |
| 고정폭 | 영문 600단위, 한글 1,200단위, 조합 중성·종성 0단위를 확인합니다. 한글의 빈 글리프와 칸 밖으로 나간 획도 검사합니다. |
| 한글 조합 | HarfBuzz로 11,172음절 전체를 NFC, NFD, 받침만 분해한 형태로 조판합니다. 각 결과의 글리프 ID와 전진 폭, 가로·세로 위치를 대조합니다. |
| 조합 규칙 자체 | 검사할 때만 자모를 임시 코드에 대응시켜 조판기의 사전 정규화를 건너뜁니다. OpenType `ccmp` 규칙만으로도 같은 음절이 되는지 확인합니다. 이 임시 매핑은 배포 파일에 들어가지 않습니다. |
| 파일 형식 | OpenType Sanitizer로 TTF와 WOFF2 16개를 검사합니다. WOFF2를 복원한 뒤 형식 변환에 따른 `head` 플래그와 체크섬 차이를 제외하고 TTF의 모든 테이블과 대조합니다. |
| 패키지 | ZIP 안의 파일 목록, 내용, 타임스탬프와 체크섬을 검사합니다. 허용 목록에 없는 파일은 압축하지 않습니다. |

[글꼴 설계](design.md)에는 한글의 크기와 위치, 옛한글과 아이콘의 지원 범위를 정리했습니다. [한글 글꼴을 고른 기준](https://yjcrocks.github.io/UnCodePro/#study)의 수치는 원본 견본을 14px로 표시해 측정한 결과입니다. 이 수치는 최종 글꼴을 검증할 때 쓰지 않습니다.

## Windows와 macOS에서 확인하기

[GitHub Actions](../.github/workflows/fonts.yml)는 Ubuntu에서 만든 설치용 ZIP을 Windows와 macOS 환경에 전달합니다. 두 환경에서는 압축을 풀고 그 안의 TTF를 해당 검사 프로세스에서만 사용합니다. 시스템에 글꼴을 설치할 필요가 없습니다.

- Windows에서는 [DirectWrite 검사](../tests/native/directwrite.cpp)가 글꼴 네 종류를 인식하는지 확인합니다. Regular와 Bold가 실제로 선택되는지도 확인합니다.
- macOS에서는 [Core Text 검사](../tests/native/coretext.c)가 패밀리 이름과 PostScript 이름, 고정폭 및 굵기 속성을 확인합니다.
- 두 검사 모두 20px 크기에서 각 줄의 맨 앞에 영문 `A`, 맨 뒤에 숫자 `9`를 붙이고 그 사이에 한글 28음절을 놓습니다. 399줄에 걸쳐 11,172음절을 모두 검사합니다. NFC와 NFD가 같은 글꼴에서 같은 글리프로 표시돼야 합니다. 영문은 12px, 한글은 24px씩 진행하고 각 글자의 위치가 일치해야 합니다.

로컬에서는 빌드가 끝난 후 `dist/desktop/`에 TTF 8개를 둔 상태에서 실행합니다. Windows에서는 저장소를 로컬 드라이브에 두고 Visual Studio의 x64 개발자 명령 프롬프트를 여세요.

```bat
cl /nologo /std:c++17 /EHsc /utf-8 tests\native\directwrite.cpp dwrite.lib /Fe:dist\directwrite.exe /Fo:dist\directwrite.obj
dist\directwrite.exe
```

macOS에서는 Xcode 명령줄 도구를 사용합니다.

```sh
clang tests/native/coretext.c -framework CoreText -framework CoreFoundation -o dist/coretext
./dist/coretext
```

이 검사는 운영체제의 글꼴 조판 결과를 확인합니다. 터미널마다 다른 커서 이동, 선택 영역, 자동 줄바꿈은 해당 앱에서 [정렬 확인용 문자열](../assets/Desktop.md)을 입력해 확인하세요.

## 브라우저에서 확인하기

빌드가 끝나면 `dist/web/index.html`에서 예문과 글꼴 조합을, `dist/web/preview.html`에서 글꼴과 굵기에 따른 글자 폭을 확인할 수 있습니다.

브라우저의 픽셀 검사까지 실행하려면 저장소 최상위 폴더에서 로컬 서버를 시작합니다.

```sh
uv run --locked python -m http.server 8000 --bind 127.0.0.1
```

[브라우저 검사 페이지](http://127.0.0.1:8000/tests/browser.html)를 열면 [검사 코드](../tests/browser.html)가 자동 실행됩니다. 스타일별로 12~36px의 글자 폭을 측정하고 20px에서 현대 한글 11,172음절을 완성형과 분해형으로 각각 그려 캔버스의 모든 픽셀을 대조합니다. 여덟 스타일이 모두 통과하면 마지막 줄에 `PASS`가 표시됩니다. 검사가 끝나면 터미널에서 Ctrl+C로 서버를 종료합니다.

## 릴리스 만들기

먼저 프로젝트 버전, 글꼴 내부 버전과 빌드 날짜를 확인합니다. [pyproject.toml](../pyproject.toml)의 버전이 `1.0.0`이면 태그는 `v1.0.0`입니다. 글꼴 내부 버전 `1.000`과 고정 시각은 [빌드 설정](../uncodepro/__init__.py)에 있습니다. 버전을 바꿀 때는 `uv lock`을 실행하고 `docs/releases/`에 새 태그와 이름이 같은 릴리스 노트를 작성합니다.

소개 페이지나 설명서만 수정한 경우에는 글꼴 내부 버전과 빌드 시각을 유지합니다. 새 ZIP에 들어 있는 TTF와 WOFF2가 이전 파일과 바이트 단위로 같은지 확인하세요.

검증을 통과한 커밋에 새 버전 태그를 붙여 푸시합니다. 아래는 첫 릴리스의 예입니다.

```sh
git tag -a v1.0.0 -m "UnCodePro 1.0.0"
git push origin v1.0.0
```

일반 브랜치와 풀 리퀘스트에서는 빌드와 검사만 실행합니다. 버전 태그를 푸시하면 같은 검사를 거친 뒤 `publish` 작업이 태그와 프로젝트 버전을 대조합니다. GitHub 릴리스에 두 ZIP과 `SHA256SUMS`를 첨부하고 다시 내려받아 체크섬을 확인합니다. 이미 있는 릴리스의 첨부 파일은 덮어쓰지 않습니다.

다운로드한 파일은 다음과 같이 확인할 수 있습니다. macOS에서는 `sha256sum --check` 대신 `shasum -a 256 -c`를 사용하세요.

```sh
gh release download v1.0.0 --dir dist/downloaded
cd dist/downloaded
sha256sum --check SHA256SUMS
```

## GitHub Pages에 배포하기

[소개 페이지](https://yjcrocks.github.io/UnCodePro/)와 [글꼴 비교 페이지](https://yjcrocks.github.io/UnCodePro/preview.html)는 같은 웹폰트를 사용합니다. 다운로드 버튼은 최신 릴리스의 ZIP 파일로 연결됩니다.

공개 저장소에서는 릴리스의 첨부 파일을 검증한 뒤 [Pages 워크플로](../.github/workflows/pages.yml)가 사이트를 배포합니다. 최신 릴리스에서 웹폰트 ZIP을 내려받아 체크섬을 확인합니다. WOFF2 8개와 CSS, 라이선스 파일에 `assets/index.html`과 `assets/preview.html`을 더해 배포합니다.

비공개 저장소에서는 글꼴 빌드와 검증, 릴리스 게시까지만 진행합니다. 웹페이지를 보려면 릴리스의 `UnCodePro-Web.zip`을 풀고 `index.html`을 여세요. 직접 빌드했다면 `dist/web/index.html`을 열면 됩니다.

웹페이지 문구만 바꾼 경우에는 `main`에 반영한 뒤 아래 명령을 실행하세요. 글꼴은 현재 릴리스와 같은 파일을 사용합니다.

```sh
gh workflow run pages.yml --ref main
```

새 저장소에 처음 배포할 때는 저장소의 **Settings → Pages**에서 배포 방식을 **GitHub Actions**로 설정하세요. `github-pages` 환경에서 배포 대상을 제한한다면 `main` 브랜치와 `v*` 태그를 허용하세요.
