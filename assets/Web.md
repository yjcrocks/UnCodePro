# UnCodePro 웹폰트

ZIP 파일을 풀고 `index.html`을 여세요. 같은 문장을 은돋움과 은바탕으로 읽어 볼 수 있습니다. 글자 크기는 14px, 줄 높이는 25px로 시작합니다. **직접 써 보기**를 눌러 평소에 쓰는 문장으로 비교해 보세요.

`preview.html`에서는 글꼴과 굵기, 크기를 바꿀 수 있습니다. 숫자 0에 빗금을 넣거나 NF 아이콘을 줄여 보세요. 입력한 글은 브라우저 안에서만 처리합니다.

브라우저에서 로컬 파일을 차단한다면 이 폴더를 웹 서버에서 열어 보세요.

## 웹사이트에 적용하기

`uncodepro.css`와 WOFF2 파일을 같은 폴더에 복사합니다. 서버에서 WOFF2 파일의 `Content-Type`을 `font/woff2`로 지정합니다. 아래 예시에서는 파일을 `/fonts/uncodepro/`에 뒀습니다.

```html
<link rel="stylesheet" href="/fonts/uncodepro/uncodepro.css">
<style>
  pre, code {
    font-family: "UnCodePro", monospace;
    font-size: 14px;
    font-weight: 400;
    line-height: 25px;
    letter-spacing: 0;
    font-synthesis: none;
  }
  code strong { font-weight: 700; }
  .terminal {
    font-family: "UnCodePro NF", monospace;
    font-feature-settings: "zero", "ss08";
  }
</style>
```

`UnCodePro`와 `UnCodePro NF`에는 은돋움을 사용했습니다. `UnCodePro Serif`와 `UnCodePro Serif NF`에는 은바탕을 사용했습니다. 기본 굵기는 400, 굵은 글씨는 700입니다. `zero`를 켜면 숫자 0에 빗금이 들어갑니다.

## 터미널 아이콘 표시하기

NF는 Nerd Font의 약자입니다. 기존 글꼴에 폴더, Git 브랜치 등의 아이콘을 더한 글꼴입니다. 위 예시의 `ss08`은 한 칸에 맞춘 아이콘을 선택하는 기능입니다.

아래 코드를 추가하면 폴더 아이콘과 경로가 함께 보입니다.

```html
<span class="terminal">&#xf07b; src/한글</span>
```

브라우저는 페이지에서 사용하는 글꼴과 굵기에 맞춰 파일을 불러옵니다. 아이콘이 필요 없다면 용량이 작은 일반판을 권합니다.

[OFL 1.1](../LICENSE) · [원본 글꼴과 아이콘의 라이선스](../NOTICE.md)
