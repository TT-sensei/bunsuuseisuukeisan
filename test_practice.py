# -*- coding: utf-8 -*-
"""分数×÷整数 しくみ図鑑：れんしゅう／とっくん追加分の検証。
- 学ぶ→れんしゅう橋渡し、れんしゅう完走（正解・不正解・未約分→約分）、
  間違い記録、とっくん克服、リロード復元、高さ<=820 を確認
"""
import subprocess, time, sys, os, json
from playwright.sync_api import sync_playwright

ROOT = '/home/hatch/workspace/bunsuuseisuukeisan'
MIRROR = '/tmp/mirrors/tt-sensei.github.io'
SHOTS = os.path.join(ROOT, 'shots')
os.makedirs(SHOTS, exist_ok=True)
PORT = 8948
CT = {'.css': 'text/css', '.js': 'application/javascript', '.png': 'image/png',
      '.webp': 'image/webp', '.jpg': 'image/jpeg', '.html': 'text/html'}

results = []
def check(name, ok, detail=''):
    results.append((name, ok, detail))
    print(('PASS' if ok else 'FAIL'), name, detail)

srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                       cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/home/hatch/.cache/ms-playwright/chromium-1254/chrome-linux64/chrome',
                              args=['--no-sandbox', '--no-proxy-server'])
        pg = b.new_page(viewport={'width': 1180, 'height': 820})
        errors = []
        pg.on('pageerror', lambda e: errors.append(str(e)))
        ext_hosts = []
        def route_handler(route):
            url = route.request.url
            path = url.split('tt-sensei.github.io/', 1)[1].split('?')[0]
            local = os.path.join(MIRROR, path)
            ext_hosts.append(url)
            if os.path.isfile(local):
                ext = os.path.splitext(local)[1]
                route.fulfill(path=local, content_type=CT.get(ext, 'application/octet-stream'))
            else:
                route.fulfill(status=404, body='')
        pg.route('https://tt-sensei.github.io/**', route_handler)
        pg.route('**://raw.githubusercontent.com/**', lambda r: r.fulfill(status=200, body=''))

        def height():
            return pg.evaluate('document.documentElement.scrollHeight')
        def mistakes():
            return pg.evaluate("JSON.parse(localStorage.getItem('bunsuuSeisuu.mistakes.v1') || '[]')")
        def stats():
            return pg.evaluate("JSON.parse(localStorage.getItem('bunsuuSeisuu.stats.v1') || 'null')")

        pg.goto(f'http://127.0.0.1:{PORT}/index.html')
        pg.wait_for_timeout(1200)
        pg.evaluate("localStorage.removeItem('bunsuuSeisuu.mistakes.v1'); localStorage.removeItem('bunsuuSeisuu.stats.v1'); location.reload();")
        pg.wait_for_timeout(1000)

        # ---- トップ：4カード＋とっくん空表示 ----
        cards = pg.evaluate("document.querySelectorAll('.entrance-card').length")
        check('入り口カード4枚', cards == 4, f'cards={cards}')
        check('とっくん空（まちがいは ないよ）', 'まちがいは ないよ' in pg.inner_text('#card-review'))
        check('とっくん空は無効', pg.evaluate("document.getElementById('card-review').disabled") is True)
        check('トップ高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '06-top.png'))

        # ---- 学ぶ→れんしゅう橋渡し ----
        pg.click('.ec-learn')
        pg.wait_for_timeout(300)
        # 初期値 2/5 × 3 のまま橋渡し
        pg.click('.bridge-btn')
        pg.wait_for_timeout(300)
        check('橋渡しで練習画面', pg.evaluate("document.getElementById('screen-practice').style.display !== 'none'"))
        q = pg.evaluate('pCur')
        check('橋渡しの問題（2/5×3）', q['n'] == 2 and q['d'] == 5 and q['k'] == 3 and q['op'] == 'mul', str(q))
        check('れんしゅう高さ<=820', height() <= 820, f"h={height()}")
        pg.click('#p-playing .quit-btn')
        pg.wait_for_timeout(200)
        check('やめる→トップ', pg.evaluate("document.getElementById('screen-top').style.display !== 'none'"))

        # ---- れんしゅう フェーズA：3問で各経路 ----
        pg.click('.ec-practice')
        pg.wait_for_timeout(300)
        pg.evaluate("""() => {
          pList = [buildQ(1,2,3,'mul'), buildQ(2,3,2,'div'), buildQ(3,4,2,'mul')];
          pIdx = 0; pCorrectCount = 0; servePractice();
        }""")
        pg.wait_for_timeout(200)
        # Q1: 1/2×3 = 3/2（約分なし）→ そのまま正解
        pg.fill('#p-ans-n', '3'); pg.fill('#p-ans-d', '2')
        pg.click('#p-submit'); pg.wait_for_timeout(250)
        fb = pg.inner_text('#p-feedback')
        check('練習Q1 正解フィードバック', 'すごいじゃん' in fb, fb)
        check('練習Q1 ナビ happy', '02-happy' in pg.evaluate("document.getElementById('p-navi-img').src"))
        pg.click('#p-next'); pg.wait_for_timeout(200)
        # Q2: 2/3÷2（答え 1/3）→ わざと間違える
        pg.fill('#p-ans-n', '5'); pg.fill('#p-ans-d', '5')
        pg.click('#p-submit'); pg.wait_for_timeout(250)
        fb = pg.inner_text('#p-feedback')
        check('練習Q2 不正解フィードバック', 'おしい' in fb and '1/3' in fb, fb)
        ms = mistakes()
        check('間違いが記録される', len(ms) == 1 and ms[0]['n'] == 2 and ms[0]['d'] == 3 and ms[0]['k'] == 2 and ms[0]['op'] == 'div', json.dumps(ms))
        pg.click('#p-next'); pg.wait_for_timeout(200)
        # Q3: 3/4×2 = 6/4（未約分）→ 値正解＋約分カード
        pg.fill('#p-ans-n', '6'); pg.fill('#p-ans-d', '4')
        pg.click('#p-submit'); pg.wait_for_timeout(250)
        fb = pg.inner_text('#p-feedback')
        check('練習Q3 未約分は正解扱い', 'せいかい' in fb and '約分' in fb, fb)
        yak_vis = pg.evaluate("document.getElementById('p-yak-card').style.display !== 'none'")
        check('練習Q3 約分カード表示', yak_vis)
        check('練習（約分カード）高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '07-practice.png'))
        pg.fill('#p-yak-n', '3'); pg.fill('#p-yak-d', '2')
        pg.click('#p-yak-btn'); pg.wait_for_timeout(250)
        yfb = pg.inner_text('#p-yak-fb')
        check('練習Q3 約分成功', 'ばっちり' in yfb, yfb)
        st = stats()
        check('統計 solved=3', st and st['solved'] == 3, str(st))
        # 最終問なので「けっかを見る」
        check('次ボタンが結果表示', 'けっか' in pg.inner_text('#p-next'))
        pg.click('#p-next'); pg.wait_for_timeout(300)
        check('練習結果画面', pg.evaluate("document.getElementById('p-result').style.display !== 'none'"))
        check('練習結果 2/3', '2 / 3' in pg.inner_text('#p-res-big'), pg.inner_text('#p-res-big'))
        check('練習結果の高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '09-practice-result.png'))

        # ---- れんしゅう フェーズB：10問完走（全問正解） ----
        pg.click('#p-res-again')
        pg.wait_for_timeout(300)
        for i in range(12):
            if pg.evaluate("document.getElementById('p-result').style.display !== 'none'"):
                break
            q = pg.evaluate('pCur')
            pg.fill('#p-ans-n', str(q['yakN'])); pg.fill('#p-ans-d', str(q['yakD']))
            pg.click('#p-submit'); pg.wait_for_timeout(200)
            pg.click('#p-next'); pg.wait_for_timeout(200)
        check('練習10問完走→結果', pg.evaluate("document.getElementById('p-result').style.display !== 'none'"))
        check('練習結果 10/10', '10 / 10' in pg.inner_text('#p-res-big'), pg.inner_text('#p-res-big'))
        st = stats()
        check('統計 solved=13', st and st['solved'] == 13, str(st))
        check('間違いはQ2の1件のまま', len(mistakes()) == 1, json.dumps(mistakes()))

        # ---- とっくん ----
        pg.click('#p-result .back-btn')
        pg.wait_for_timeout(300)
        check('トップでとっくん有効', pg.evaluate("document.getElementById('card-review').disabled") is False)
        check('とっくん件数表示', '1 問' in pg.inner_text('#card-review'), pg.inner_text('#card-review'))
        pg.click('#card-review')
        pg.wait_for_timeout(300)
        check('とっくん画面', 'とっくん' in pg.inner_text('#p-title'))
        q = pg.evaluate('pCur')
        check('とっくんは記録した問題', q['n'] == 2 and q['d'] == 3 and q['k'] == 2 and q['op'] == 'div', str(q))
        check('とっくん高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '08-review.png'))
        # 1回目はわざと間違える→記録に残る
        pg.fill('#p-ans-n', '9'); pg.fill('#p-ans-d', '9')
        pg.click('#p-submit'); pg.wait_for_timeout(250)
        fb = pg.inner_text('#p-feedback')
        check('とっくん不正解フィードバック', 'おしい' in fb and 'また後で出る' in fb, fb)
        check('間違いは残る', len(mistakes()) == 1)
        pg.click('#p-next'); pg.wait_for_timeout(300)
        check('とっくん結果（のこり表示）', 'のこり 1 問' in pg.inner_text('#p-res-detail'), pg.inner_text('#p-res-detail'))
        # もう一度→今度は正解して克服
        pg.click('#p-res-again')
        pg.wait_for_timeout(300)
        pg.fill('#p-ans-n', '1'); pg.fill('#p-ans-d', '3')
        pg.click('#p-submit'); pg.wait_for_timeout(250)
        fb = pg.inner_text('#p-feedback')
        check('克服フィードバック', '克服' in fb, fb)
        check('記録から消える', len(mistakes()) == 0, json.dumps(mistakes()))
        st = stats()
        check('統計 overcome=1', st and st['overcome'] == 1, str(st))
        pg.click('#p-next'); pg.wait_for_timeout(300)
        check('ぜんぶ克服！表示', 'ぜんぶ克服' in pg.inner_text('#p-res-big'), pg.inner_text('#p-res-big'))
        check('とっくん結果の高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '10-review-result.png'))

        # ---- リロード復元 ----
        pg.reload(); pg.wait_for_timeout(1000)
        check('リロード後も間違い0件', len(mistakes()) == 0)
        check('リロード後 とっくん空表示', 'まちがいは ないよ' in pg.inner_text('#card-review'))
        tstats = pg.inner_text('#top-stats')
        check('トップに学習の記録', '13 問' in tstats and '克服 1 問' in tstats, tstats)
        st = stats()
        check('統計が復元される', st and st['solved'] == 13 and st['overcome'] == 1, str(st))

        # ---- 外部リクエスト／エラー ----
        bad = [u for u in ext_hosts if 'edu-effects' not in u and 'sounds-recipe' not in u and 'navi-character' not in u]
        check('外部は自前基盤のみ', len(bad) == 0, str(bad[:3]))
        check('ページエラーなし', len(errors) == 0, '; '.join(errors[:3]))
        b.close()
finally:
    srv.terminate()

fails = [r for r in results if not r[1]]
print(f'\n== {len(results) - len(fails)}/{len(results)} PASS ==')
sys.exit(1 if fails else 0)
