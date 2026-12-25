#!/usr/bin/env python3
"""配るもの（ブラウザ版の HTML 1 つと、Windows 用のアプリ EXE 1 つ）を作る。

    python3 build_app.py          # ふだん（画面を直したとき）。EXE は作り直さない
    python3 build_app.py --exe    # app/ の中身（起動アプリ）を直したときだけ。EXE も作り直す

1. A3見開き作成ツール.html（編集用。pdf-lib と pdf.js を cdnjs から読み込む）の部品の読み込みを、
   vendor/ に置いたファイルの中身に置き換えて、app/tool.html（外部の部品がいらない 1 つの HTML）を作る
2. EXE と Edge の部品（WebView2 の DLL 3 つ）は app/exe/ に置いてあるものを使う。--exe のときだけ、
   app/ の起動アプリ（.NET Framework 4.8 + WebView2）をビルドして置き換える。
   EXE はツール本体も部品も中に持たず、同じフォルダのものを読むので、画面を直しても EXE は同じまま
   （作り直すたびに指紋が変わって、ウイルス対策ソフトに止められるのを防ぐ）
3. dist/ に A3見開き作成ツール.html（ブラウザ版。アプリ版の画面にもなる）・A3見開き作成ツール.exe・部品の DLL と、
   それを全部入れた A3MihirakiTool.zip を作る。
   GitHub のリリースには日本語のファイル名を置けないので、配るのは ZIP（名前は英数字）にする
4. 公開ページ（GitHub Pages）用に、部品入りの HTML を index.html としてコピーする
   （外部のサイトから部品を読まないので、会社でそのサイトが止められても開ける）
"""
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / 'A3見開き作成ツール.html'
TOOL = HERE / 'app' / 'tool.html'
BUILT = HERE / 'app' / 'bin' / 'Release' / 'net48'
EXE_DIR = HERE / 'app' / 'exe'                        # 配る EXE と部品（git に入れて、同じものを使い続ける）
EXE = EXE_DIR / 'A3見開き作成ツール.exe'
# Edge の部品（Microsoft の署名付き）：ビルドしてできた場所 → 配るときの名前
PARTS = {'Microsoft.Web.WebView2.Core.dll': 'Microsoft.Web.WebView2.Core.dll',
         'Microsoft.Web.WebView2.WinForms.dll': 'Microsoft.Web.WebView2.WinForms.dll',
         'runtimes/win-x86/native/WebView2Loader.dll': 'WebView2Loader.dll'}
DIST = HERE / 'dist'
APP_NAME = 'A3見開き作成ツール.exe'
HTML_NAME = 'A3見開き作成ツール.html'
ZIP_NAME = 'A3MihirakiTool.zip'
CDN = 'https://cdnjs.cloudflare.com/ajax/libs'


class ShiftJisName(zipfile.ZipInfo):
    """ZIP の中の日本語のファイル名を Shift_JIS で書く（日本語の Windows で展開しても文字化けしないように）。"""
    def _encodeFilenameFlags(self):
        return self.filename.encode('cp932'), self.flag_bits & ~0x800


def vendor(name):
    text = (HERE / 'vendor' / name).read_text(encoding='utf-8')
    if '</script' in text.lower() or '<!--' in text:
        raise SystemExit(f'{name} に </script> などが含まれていて、そのままでは HTML に入れられません')
    return text


def replace_once(html, old, new):
    if html.count(old) != 1:
        raise SystemExit(f'置き換える場所が見つかりません: {old}')
    return html.replace(old, new)


# 1. 外部の部品がいらない HTML
html = SRC.read_text(encoding='utf-8')
html = replace_once(html, f'<script src="{CDN}/pdf-lib/1.17.1/pdf-lib.min.js"></script>',
                    '<script>\n/* pdf-lib 1.17.1 https://pdf-lib.js.org  MIT License (c) 2019 Andrew Dillon */\n'
                    + vendor('pdf-lib.min.js') + '\n</script>')
html = replace_once(html, f'<script src="{CDN}/pdf.js/3.11.174/pdf.min.js"></script>',
                    '<script>\n' + vendor('pdf.min.js') + '\n</script>')
html = replace_once(html, f'<script id="pdfWorkerSrc" type="text/plain" data-src="{CDN}/pdf.js/3.11.174/pdf.worker.min.js"></script>',
                    '<script id="pdfWorkerSrc" type="text/plain">\n' + vendor('pdf.worker.min.js') + '\n</script>')
if 'cdnjs.cloudflare.com' in html or 'cdn.jsdelivr.net' in html:
    raise SystemExit('まだ外部の部品を読み込む場所が残っています')
TOOL.write_text(html, encoding='utf-8')
print(f'app/tool.html を作りました（{TOOL.stat().st_size // 1024} KB）')

# 2. アプリ（--exe のときだけ作り直す）
if '--exe' in sys.argv or not all((EXE_DIR / n).exists() for n in [EXE.name, *PARTS.values()]):
    print('> dotnet build -c Release')
    subprocess.run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=HERE / 'app', check=True)
    EXE_DIR.mkdir(exist_ok=True)
    shutil.copy2(BUILT / 'A3MihirakiTool.exe', EXE)
    for src, name in PARTS.items():
        shutil.copy2(BUILT / src, EXE_DIR / name)
    print('EXE を作り直しました。指紋が変わるので、システム担当への依頼文の SHA-256 も直してください')
else:
    print('EXE は app/exe/ のものをそのまま使います（作り直すときは --exe）')

# 3. 配るもの
if DIST.exists():
    shutil.rmtree(DIST)
DIST.mkdir()
files = [(TOOL, HTML_NAME), (EXE, APP_NAME)] + [(EXE_DIR / name, name) for name in PARTS.values()]
for src, name in files:
    shutil.copy2(src, DIST / name)
with zipfile.ZipFile(DIST / ZIP_NAME, 'w') as z:
    for src, name in files:
        info = ShiftJisName.from_file(src, name)
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, src.read_bytes())

# 4. 公開ページ
shutil.copy2(TOOL, HERE / 'index.html')
print('index.html（公開ページ）を作りました')
for f in sorted(DIST.iterdir()):
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    print(f'dist/{f.name} を作りました（{f.stat().st_size // 1024} KB）  SHA-256 {sha}')
