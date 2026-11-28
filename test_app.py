# -*- coding: utf-8 -*-
"""分数×÷整数 しくみ図鑑（うちの形版）の検証。
- 外部URL(tt-sensei.github.io)は /tmp/mirrors へ差し替え
- 学ぶ(×/÷)・クイズ完走・ハイスコア保存・音ON/OFF保存・高さ<=820 を確認
"""
import subprocess, time, sys, os
from playwright.sync_api import sync_playwright

ROOT = '/home/hatch/workspace/bunsuuseisuukeisan'
MIRROR = '/tmp/mirrors/tt-sensei.github.io'
SHOTS = os.path.join(ROOT, 'shots')
os.makedirs(SHOTS, exist_ok=True)
PORT = 8947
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
        def visible(sel):
            return pg.evaluate(f"!!document.querySelector('{sel}') && document.querySelector('{sel}').offsetParent !== null || document.querySelector('{sel}') && getComputedStyle(document.querySelector('{sel}')).display !== 'none' && document.querySelector('{sel}').closest('div').style.display !== 'none'")

        pg.goto(f'http://127.0.0.1:{PORT}/index.html')
        pg.wait_for_timeout(1200)

        # ---- トップ画面 ----
        check('トップ表示', pg.evaluate("document.getElementById('screen-top').style.display !== 'none'"))
        check('トップ高さ<=820', height() <= 820, f"h={height()}")
        hero_ok = pg.evaluate("!!document.querySelector('.hero-img') && document.querySelector('.hero-img').naturalWidth > 0")
        check('場面イラスト読込', hero_ok)
        pg.screenshot(path=os.path.join(SHOTS, '01-top.png'))

        # ---- 音ON/OFFの保存 ----
        pg.click('#sound-toggle')
        snd = pg.evaluate("JSON.parse(localStorage.getItem('bunsuuSeisuu.settings.v1')).sound")
        check('音OFF保存', snd is False, f'sound={snd}')
        check('音OFF表示', 'OFF' in pg.inner_text('#sound-toggle'))
        pg.reload(); pg.wait_for_timeout(800)
        check('音OFF復元', 'OFF' in pg.inner_text('#sound-toggle'))
        pg.click('#sound-toggle')
        snd = pg.evaluate("JSON.parse(localStorage.getItem('bunsuuSeisuu.settings.v1')).sound")
        check('音ON保存', snd is True)

        # ---- 学ぶ：かけ算 ----
        pg.click('.ec-learn')
        pg.wait_for_timeout(300)
        check('学ぶ画面表示', pg.evaluate("document.getElementById('screen-learn').style.display !== 'none'"))
        nsq = pg.evaluate("document.querySelectorAll('#squares .unit-sq').length")
        exp = pg.inner_text('#exp-card')
        check('かけ算の図（3つ）', nsq == 3, f'sq={nsq}')
        check('かけ算の解説', '分子を' in exp and '2 × 3' in exp)
        check('学ぶ（×）高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '02-learn-mul.png'))

        # ---- 学ぶ：わり算 ----
        pg.click('#btn-div')
        pg.wait_for_timeout(300)
        nsq = pg.evaluate("document.querySelectorAll('#squares .unit-sq').length")
        exp = pg.inner_text('#exp-card')
        check('わり算の図（1つ）', nsq == 1, f'sq={nsq}')
        check('わり算の解説', '等しく分けます' in exp)
        check('学ぶ（÷）高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '03-learn-div.png'))

        # わり算の最悪ケース：分子がわり切れるヒント行が出る入力
        pg.fill('#inp-n', '6'); pg.fill('#inp-d', '7'); pg.fill('#inp-k', '3')
        pg.wait_for_timeout(300)
        exp = pg.inner_text('#exp-card')
        check('わり算ヒント行', 'わりきれるので' in exp)
        check('学ぶ（÷・最悪）高さ<=820', height() <= 820, f"h={height()}")

        # ---- 学ぶ：案内役の表情切替（途中約分ヒント） ----
        pg.click('#btn-mul')
        pg.fill('#inp-n', '3'); pg.fill('#inp-d', '6'); pg.fill('#inp-k', '4')
        pg.wait_for_timeout(300)
        src = pg.evaluate("document.getElementById('learn-navi-img').src")
        check('案内役ヒント表情(04-idea)', '04-idea' in src, src.split('/')[-1])
        check('学ぶ（入力変更後）高さ<=820', height() <= 820, f"h={height()}")

        # ---- クイズ ----
        pg.click('.back-btn')  # トップへ
        pg.wait_for_timeout(200)
        pg.click('.ec-quiz')
        pg.wait_for_timeout(300)
        check('クイズ開始画面', pg.evaluate("document.getElementById('quiz-start').style.display !== 'none'"))
        check('クイズ開始画面の高さ<=820', height() <= 820, f"h={height()}")
        pg.click('.start-btn')
        pg.wait_for_timeout(400)
        check('プレイ中表示', pg.evaluate("document.getElementById('quiz-playing').style.display !== 'none'"))
        check('問題が出る', len(pg.inner_text('#q-expr')) > 0)
        check('プレイ中（初期）高さ<=820', height() <= 820, f"h={height()}")

        # 決定的な最悪ケース問題（途中約分ヒント＋約分カード同時表示）
        pg.evaluate("""() => {
          currentQ = {n:4, d:6, k:2, op:'mul', ansN:8, ansD:6, canYak:true, yakN:4, yakD:3, midG:2};
          renderQuestion(currentQ);
          document.getElementById('feedback').innerHTML = '';
          document.getElementById('midstep-card').style.display = 'none';
          document.getElementById('yakubun-card').style.display = 'none';
          document.getElementById('next-btn').classList.add('hidden');
          document.getElementById('submit-btn').disabled = false;
          ['ans-n','ans-d'].forEach(id => { const e = document.getElementById(id); e.value=''; e.className='ans-input'; });
        }""")
        pg.fill('#ans-n', '4'); pg.fill('#ans-d', '3')
        pg.click('#submit-btn')
        pg.wait_for_timeout(300)
        fb = pg.inner_text('#feedback')
        check('正解フィードバック', 'せいかい' in fb, fb)
        check('ナビ happy 表情', '02-happy' in pg.evaluate("document.getElementById('q-navi-img').src"))
        both = pg.evaluate("document.getElementById('midstep-card').offsetParent !== null && document.getElementById('yakubun-card').offsetParent !== null")
        check('ヒント＋約分カード同時表示', both)
        check('プレイ中（最悪）高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '04-quiz.png'))
        # 約分ボーナス（自動で入っているはず）
        yfb = pg.inner_text('#yak-fb')
        check('約分ボーナス自動付与', '+5点' in yfb, yfb)
        score1 = pg.evaluate('score')
        check('スコア加算', score1 == 15, f'score={score1}')

        # 次の問題へ → わざと間違える
        pg.click('#next-btn')
        pg.wait_for_timeout(300)
        pg.fill('#ans-n', '99'); pg.fill('#ans-d', '99')
        pg.click('#submit-btn')
        pg.wait_for_timeout(300)
        fb = pg.inner_text('#feedback')
        check('不正解フィードバック', 'ざんねん' in fb, fb)
        check('ナビ encouraging 表情', '07-encouraging' in pg.evaluate("document.getElementById('q-navi-img').src"))
        check('プレイ中（不正解）高さ<=820', height() <= 820, f"h={height()}")

        # 未約分で答える→約分中パス
        found = False
        for _ in range(12):
            pg.click('#next-btn'); pg.wait_for_timeout(200)
            q = pg.evaluate('currentQ')
            if q and q['canYak']:
                pg.fill('#ans-n', str(q['ansN'])); pg.fill('#ans-d', str(q['ansD']))
                pg.click('#submit-btn'); pg.wait_for_timeout(250)
                t = pg.inner_text('#q-timer')
                if '約分中' in t:
                    found = True
                    pg.fill('#yak-n', str(q['yakN'])); pg.fill('#yak-d', str(q['yakD']))
                    pg.click('#yak-btn'); pg.wait_for_timeout(250)
                    yfb = pg.inner_text('#yak-fb')
                    check('約分カードで正解', '+5点' in yfb, yfb)
                break
            else:
                # 約分できない問題は正解して次へ
                pg.fill('#ans-n', str(q['yakN'])); pg.fill('#ans-d', str(q['yakD']))
                pg.click('#submit-btn'); pg.wait_for_timeout(200)
        check('未約分→約分中パス', found)

        # ---- 結果画面（タイマーを1秒にして終了） ----
        pg.evaluate('timerSec = 1')
        pg.wait_for_timeout(2200)
        res_vis = pg.evaluate("document.getElementById('result-screen').offsetParent !== null")
        check('結果画面表示', res_vis)
        res_score = pg.inner_text('#res-score')
        hi = pg.evaluate("localStorage.getItem('frac_hiscore_v2')")
        final_score = pg.evaluate('score')
        check('ハイスコア保存', hi == str(final_score) and final_score > 0, f'hi={hi} score={final_score}')
        check('結果スコア表示', res_score == f'{final_score} 点', res_score)
        check('結果ナビ設定', len(pg.evaluate("document.getElementById('res-navi-text').textContent")) > 0)
        check('結果画面の高さ<=820', height() <= 820, f"h={height()}")
        pg.screenshot(path=os.path.join(SHOTS, '05-result.png'))

        # ---- 外部リクエスト ----
        bad = [u for u in ext_hosts if 'edu-effects' not in u and 'sounds-recipe' not in u and 'navi-character' not in u]
        check('外部は自前基盤のみ', len(bad) == 0, str(bad[:3]))
        check('ページエラーなし', len(errors) == 0, '; '.join(errors[:3]))
        b.close()
finally:
    srv.terminate()

fails = [r for r in results if not r[1]]
print(f'\n== {len(results) - len(fails)}/{len(results)} PASS ==')
sys.exit(1 if fails else 0)
