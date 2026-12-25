# UnCodePro 설치 안내

코드와 한국어 설명을 함께 읽기 위한 고정폭 글꼴입니다. 한글 한 글자가 영문 두 글자와 같은 폭을 차지합니다.

코드와 주석에는 은돋움을 권합니다. 긴 문서를 읽을 때는 은바탕을 먼저 써 보세요.

| 글꼴 이름 | 영문 | 한글 |
| --- | --- | --- |
| UnCodePro | Source Code Pro | 은돋움 |
| UnCodePro Serif | Source Code Pro | 은바탕 |
| UnCodePro NF | SauceCodePro Nerd Font | 은돋움 |
| UnCodePro Serif NF | SauceCodePro Nerd Font | 은바탕 |

NF는 Nerd Font의 약자입니다. 기존 글꼴에 개발 도구에서 쓰는 아이콘을 추가한 버전입니다. 폴더나 Git 브랜치 아이콘이 필요하면 NF를 선택하세요. 어떤 아이콘을 어디에 표시할지는 앱이나 테마가 정합니다. 아이콘을 쓰지 않는다면 일반판으로 충분합니다.

## 설치

1. ZIP을 로컬 폴더에 풉니다. 이전 버전을 교체한다면 같은 이름의 글꼴을 먼저 제거합니다.
2. Windows에서는 TTF 파일을 선택한 뒤 마우스 오른쪽 버튼을 눌러 **설치**를 선택합니다. macOS에서는 **서체 관리자**에 TTF 파일을 추가합니다.
3. 터미널과 편집기를 다시 열고 위 표의 글꼴 이름을 선택합니다. 문자 간격은 기본값으로 둡니다.

아래는 VS Code의 `settings.json` 예시입니다. 편집기에는 일반판을, 터미널에는 NF를 지정합니다.

```json
{
  "editor.fontFamily": "'UnCodePro', monospace",
  "editor.fontWeight": "400",
  "editor.letterSpacing": 0,
  "terminal.integrated.fontFamily": "UnCodePro NF"
}
```

Windows Terminal에서는 프로필의 **모양** 설정에서 글꼴을 선택합니다.
macOS 터미널이나 iTerm2에서 비ASCII 문자용 글꼴을 따로 설정했다면 그 항목에도 같은 글꼴을 지정하세요.

## 글자 폭 확인

아래 세 줄의 막대가 같은 열에 오면 영문과 한글의 폭이 맞습니다.
마지막 줄은 유니코드 자모로 분해한 문자열입니다.

```text
|12345678|ABCD|
|가나다라|한글|
|가나다라|한글|
```

큰 아이콘이 다음 글자와 겹치면 한 칸 띄어 보세요.
OpenType 기능을 지원하는 앱에서는 `ss08`을 켜서 NF 아이콘을 줄일 수 있습니다. `zero`를 켜면 숫자 0에 빗금이 들어갑니다.
자모를 한 글자씩 따로 그리는 앱에서는 완성형(NFC) 입력을 권합니다.

[OFL 1.1](../LICENSE) · [원본 글꼴과 아이콘의 라이선스](../NOTICE.md)
