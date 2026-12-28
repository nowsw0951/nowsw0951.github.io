"""Build the six static MBOS pages using only Python's standard library.

Run from any directory: python scripts/build_mbos.py
The supplied docs are authoring inputs, never runtime/public JSON endpoints.
"""
from pathlib import Path
import html
import json
import re
import shutil
import struct
import copy

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'docs/mbos-v1.0.0-public'
TIPS = ROOT / 'docs/mbos-tips-addon-v1.0.0'
ORIGIN = 'https://nowsw0951.github.io'
GAME = 'https://yurupuz.itch.io/mbos'
UPDATE_ROOT = ROOT / 'docs/MBOS-website-update-20261031-rev2/mbos-website-update-20261031'
LATEST_UPDATE = json.loads((UPDATE_ROOT / 'updates.json').read_text(encoding='utf-8'))
ITEM_UPDATES = {item['id']: item for item in LATEST_UPDATE['item_overrides']}
COPY_BLOCKS = {block['id']: block for block in LATEST_UPDATE['copy_blocks']}


def current_catalogue(items):
    """Apply the dated delta last, without changing unrelated stats or secret entries."""
    result = copy.deepcopy(items)
    by_id = {item['id']: item for item in result}
    for item_id, override in ITEM_UPDATES.items():
        item = by_id[item_id]
        if item['is_secret'] or item['category'] != override['category']:
            raise ValueError(f'Latest update does not match a public food: {item_id}')
        item['description'] = {lang: terminology(text, lang) for lang, text in override['description'].items()}
        for operation in override['catalogue_operations']:
            if operation['action'] != 'upsert':
                raise ValueError('Unsupported catalogue update')
            entries = item.setdefault(operation['array'], [])
            matches = [entry for entry in entries if all(entry.get(key) == value for key, value in operation['match'].items())]
            if len(matches) > 1:
                raise ValueError(f'Duplicate effect: {item_id}')
            if matches:
                matches[0].update(copy.deepcopy(operation['fields']))
            else:
                entries.append(copy.deepcopy(operation['fields']))
    return result


def terminology(text, lang):
    if lang == 'ja':
        return text.replace('会心の一撃', 'クリティカル').replace('会心', 'クリティカル').replace('攻撃力', '玉の威力').replace('ボール威力', '玉の威力')
    return text


CATALOGUE = current_catalogue(json.loads((SOURCE / 'data/catalogue.json').read_text(encoding='utf-8'))['items'])
ASSETS = {a['id']: a for a in json.loads((SOURCE / 'data/asset-manifest.json').read_text(encoding='utf-8'))['assets']}
TITLE = {'ja': 'ミチコがバイトでシェイプアップ', 'en': 'Michiko! Break Out of Shape!'}
MEDIA = json.loads((ROOT / 'scripts/mbos-media.json').read_text(encoding='utf-8'))
DISPLAY_SOURCE = ROOT / 'docs/MBOS-display-copy-replacements-v1.0.0/display-overrides.json'
DISPLAY_OVERRIDES = {item['id']: item for item in json.loads(DISPLAY_SOURCE.read_text(encoding='utf-8'))['items']}


def esc(value):
    return html.escape(str(value), quote=True)


def pick(lang, ja, en):
    return ja if lang == 'ja' else en


def base(lang):
    return '/jp/mbos/' if lang == 'ja' else '/mbos/'


def display_description(item, lang):
    """The dated game update takes precedence over earlier display-only copy."""
    if item['id'] in ITEM_UPDATES:
        return terminology(ITEM_UPDATES[item['id']]['description'][lang], lang)
    override = DISPLAY_OVERRIDES.get(item['id'])
    text = override['description_after'][lang] if override else item['description'][lang]
    return terminology(text, lang)


def media_path(relative):
    path = (ROOT / relative).resolve()
    if not path.is_relative_to(ROOT / 'assets/mbos') or path.suffix.lower() != '.png':
        raise ValueError(f'MBOS media must be a PNG inside assets/mbos: {relative}')
    return path


def png_dimensions(path):
    with path.open('rb') as handle:
        header = handle.read(24)
    if len(header) != 24 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
        raise ValueError(f'Not a PNG: {path}')
    return struct.unpack('>II', header[16:24])


def localized_asset(asset_id, lang):
    # New localized screenshots can be maintained in MEDIA without altering the source manifest.
    asset = dict(ASSETS.get(asset_id, {}))
    if asset_id == 'cover-itch':
        relative = MEDIA['cover'][lang]
    elif asset_id in MEDIA['screenshots']:
        screen = MEDIA['screenshots'][asset_id]
        actual_lang = lang if media_path(screen[lang]).is_file() else 'ja'
        relative = screen[actual_lang]
        asset['image_language'] = actual_lang
        asset['alt'] = dict(screen['label'])
        if actual_lang == lang and screen.get('alt', {}).get(lang):
            asset['alt'][lang] = screen['alt'][lang]
        elif lang == 'en':
            asset['alt']['en'] += ' (Japanese)' if actual_lang == 'ja' else ' (English)'
    else:
        return dict(ASSETS[asset_id])
    asset['width'], asset['height'] = png_dimensions(media_path(relative))
    asset['path'] = '/' + relative
    return asset


def image(asset_id, lang, alt=None, eager=False, cls=''):
    asset = localized_asset(asset_id, lang)
    path = asset['path'].replace('images/web/', '/assets/mbos/')
    return (f'<img src="{esc(path)}" alt="{esc(alt if alt is not None else asset["alt"][lang])}" '
            f'width="{asset["width"]}" height="{asset["height"]}" class="{esc(cls)}" '
            f'loading="{"eager" if eager else "lazy"}" decoding="async">')


def play(lang, secondary=False):
    return (f'<a class="btn {"" if secondary else "primary"}" href="{GAME}" target="_blank" rel="noopener noreferrer">'
            f'{pick(lang, "itch.ioで無料で遊ぶ", "Play free on itch.io")} <span aria-hidden="true">↗</span></a>')


def inline(text, lang, link_items=False):
    # These source documents use only bold text and plain item names inline.
    text = esc(text)
    if link_items:
        # Shop labels such as かたさ＋ also occur as stat changes, not item names.
        names = {esc(i['name'][lang]): i['id'] for i in CATALOGUE if not i['is_secret'] and i['category'] != 'shop'}
        pattern = '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        if lang == 'en':
            pattern = rf'(?<![A-Za-z])(?:{pattern})(?![A-Za-z])'
        text = re.sub(pattern, lambda m: f'<a class="item-link" href="{base(lang)}guide/#{names[m[0]]}">{m[0]}</a>', text)
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)


def markdown(text, lang, link_items=False):
    """Render the deliberately small Markdown subset in the supplied copy."""
    lines = text.strip().splitlines()
    out = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        if line.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?', c) for c in cells):
                    rows.append(cells)
                i += 1
            label = pick(lang, '比較・操作表', 'Comparison or controls table')
            out.append(f'<div class="table-scroll" role="region" tabindex="0" aria-label="{label}"><table>')
            for r, cells in enumerate(rows):
                if r == 0:
                    out.append('<thead><tr>' + ''.join(f'<th scope="col">{inline(c, lang, link_items)}</th>' for c in cells) + '</tr></thead><tbody>')
                else:
                    out.append('<tr>' + ''.join(f'<td>{inline(c, lang, link_items)}</td>' for c in cells) + '</tr>')
            out.append('</tbody></table></div>')
            continue
        if line.startswith('- ') or re.match(r'^\d+\. ', line):
            ordered = not line.startswith('- ')
            tag = 'ol' if ordered else 'ul'
            out.append(f'<{tag}>')
            while i < len(lines):
                match = re.match(r'^\d+\. (.*)' if ordered else r'^- (.*)', lines[i].strip())
                if not match:
                    break
                out.append(f'<li>{inline(match[1], lang, link_items)}</li>')
                i += 1
            out.append(f'</{tag}>')
            continue
        if line.startswith('### '):
            out.append(f'<h3>{inline(line[4:], lang)}</h3>')
            i += 1
            continue
        paragraph = []
        while i < len(lines) and lines[i].strip():
            paragraph.append(lines[i].strip())
            i += 1
        out.append(f'<p>{inline(" ".join(paragraph), lang, link_items)}</p>')
    return '\n'.join(out)


def sections(path):
    text = path.read_text(encoding='utf-8')
    parts = re.split(r'^## (.+)\s*$', text, flags=re.M)
    intro = re.sub(r'^# .+\n', '', parts[0], count=1).strip()
    return intro, [(parts[n].strip(), parts[n + 1].strip()) for n in range(1, len(parts), 2)]


def footer(lang):
    home = '/jp/' if lang == 'ja' else '/'
    return f'''<footer><div class="wrap footer-grid"><div>© YuruPuz Studio</div><div class="right">
      <a href="{home}">{pick(lang, 'スタジオの作品', 'Studio games')}</a>
      <a href="{base(lang)}">{pick(lang, 'ゲーム紹介', 'About the game')}</a>
      <a href="{base(lang)}guide/">{pick(lang, 'アイテムガイド', 'Item guide')}</a>
      <a href="{base(lang)}tips/">{pick(lang, '攻略ヒント', 'Shaping tips')}</a>
      <a href="{home}privacy.html">{pick(lang, 'プライバシーポリシー', 'Privacy Policy')}</a>
      <a href="{home}terms.html">{pick(lang, '利用規約', 'Terms of Use')}</a>
      <a href="#top">{pick(lang, 'トップへ', 'Back to top')} ↑</a>
    </div></div></footer>'''


def document(lang, kind, title, description, body):
    suffix = '' if kind == 'about' else f'{kind}/'
    current = base(lang) + suffix
    ja = base('ja') + suffix
    en = base('en') + suffix
    home = '/jp/' if lang == 'ja' else '/'
    links = [('about', '', pick(lang, 'ゲーム紹介', 'Overview')), ('guide', 'guide/', pick(lang, 'アイテムガイド', 'Item guide')), ('tips', 'tips/', pick(lang, '攻略ヒント', 'Shaping tips'))]
    nav = ''.join(f'<a href="{base(lang)}{path}" {"aria-current=\"page\"" if key == kind else ""}>{label}</a>' for key, path, label in links)
    locale = 'ja_JP' if lang == 'ja' else 'en_US'
    other_locale = 'en_US' if lang == 'ja' else 'ja_JP'
    full_title = title + ' | YuruPuz Studio'
    cover = localized_asset('cover-itch', lang)
    return f'''<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(full_title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{ORIGIN}{current}">
  <link rel="alternate" hreflang="ja" href="{ORIGIN}{ja}">
  <link rel="alternate" hreflang="en" href="{ORIGIN}{en}">
  <link rel="alternate" hreflang="x-default" href="{ORIGIN}{en}">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="YuruPuz Studio">
  <meta property="og:title" content="{esc(full_title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{ORIGIN}{current}">
  <meta property="og:locale" content="{locale}">
  <meta property="og:locale:alternate" content="{other_locale}">
  <meta property="og:image" content="{ORIGIN}{cover['path']}">
  <meta property="og:image:width" content="{cover['width']}">
  <meta property="og:image:height" content="{cover['height']}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(full_title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{ORIGIN}{cover['path']}">
  <meta name="theme-color" content="#fff9eb">
  <link rel="icon" type="image/png" sizes="64x64" href="/assets/favicon.png?v=yurupuz">
  <link rel="apple-touch-icon" href="/assets/apple-touch-icon.png?v=yurupuz">
  <link rel="stylesheet" href="/assets/home.css">
  <link rel="stylesheet" href="/assets/mbos.css">
  <script src="/assets/mbos.js" defer></script>
</head>
<body class="mbos-page {kind}-page">
<a class="skip-link" href="#content">{pick(lang, '本文へスキップ', 'Skip to content')}</a>
<header class="site-header"><div class="wrap nav">
  <a class="brand" href="{home}"><span class="brand-badge"><img src="/assets/YuruPuzStudio_Logo_black_sq.png" width="38" height="38" alt=""></span><span>YuruPuz Studio</span></a>
  <div class="lang" aria-label="{pick(lang, '言語切り替え', 'Language')}">
    <a href="{en}" lang="en" hreflang="en" {"aria-current=\"page\" class=\"active\"" if lang == 'en' else ''}>EN</a>
    <a href="{ja}" lang="ja" hreflang="ja" {"aria-current=\"page\" class=\"active\"" if lang == 'ja' else ''}>JA</a>
  </div>
</div></header>
<div id="top" class="wrap game-navigation"><a class="game-home" href="{base(lang)}">{pick(lang, 'ミチコがバイトでシェイプアップ', 'Michiko! Break Out of Shape!')}</a><nav aria-label="{pick(lang, 'ゲームのページ', 'Game pages')}">{nav}</nav></div>
<main id="content" class="wrap">{body}</main>
{footer(lang)}
</body>
</html>
'''


def heading(kicker, title, text=''):
    return f'<div class="section-heading"><p class="eyebrow">{kicker}</p><h2>{title}</h2>{f"<p>{text}</p>" if text else ""}</div>'


def update_copy(key, lang):
    return terminology(COPY_BLOCKS[key]['text'][lang], lang)


# Only approved website copy is rendered here.
def mobile_controls_block(lang):
    title = COPY_BLOCKS['touch-and-hybrid-controls']['heading'][lang]
    return f'''<section id="mobile-controls" class="section-space mobile-controls-section">{heading('TOUCH & AUTO FIRE', esc(title))}
      <div class="mobile-controls-layout"><div class="mobile-controls-copy"><div class="prose">{markdown(update_copy('touch-and-hybrid-controls', lang), lang)}</div>
        <p class="small-note">{pick(lang, '発射方法は設定でSpace／クリック／じどう（パネルつき）から選べます。パネル操作中は、移動と照準それぞれでパネル入力が優先されます。', 'Choose Space, click, or Auto Fire + Panel in the firing settings. Active panel input takes priority separately for movement and aim.')}</p>
      </div><div class="mobile-controls-preview"><p class="eyebrow">CONTROL PANEL</p>
        {screenshot('auto-fire', lang, pick(lang, '自動発射ON：画面左下に操作パネルを表示。', 'Auto Fire ON — the control panel is at the lower left.'))}
      </div></div>
      <details id="precise-movement" class="rule-details"><summary>{esc(COPY_BLOCKS['precise-movement']['heading'][lang])}</summary><div class="prose">{markdown(update_copy('precise-movement', lang), lang)}</div></details>
      <aside id="mobile-saving" class="saving-note"><h3>{esc(COPY_BLOCKS['mobile-saving-note']['heading'][lang])}</h3><div class="prose">{markdown(update_copy('mobile-saving-note', lang), lang)}</div></aside>
    </section>'''


def screenshot(asset_id, lang, caption):
    asset = localized_asset(asset_id, lang)
    suffix = '' if lang == 'ja' else (' · Japanese game screen' if asset['image_language'] == 'ja' else ' · English game screen')
    supplied_caption = MEDIA['screenshots'][asset_id].get('caption', {}).get(lang)
    caption_text = supplied_caption if supplied_caption and asset['image_language'] == lang else caption + suffix
    path = asset['path']
    note = ''
    if asset_id == 'upgrades-reference':
        note = f'<p class="screenshot-note">{pick(lang, "画像は更新前の表示例です。最新の効果はアイテムガイドをご確認ください。", "This screenshot predates the update. Check the item guide for current effects.")} <a href="{base(lang)}guide/">{pick(lang, "最新の効果を見る", "Current item effects")} →</a></p>'
    return f'<figure class="game-screen"><a href="{path}" target="_blank" rel="noopener noreferrer" aria-label="{pick(lang, "画像を大きく表示", "Open full-size screenshot")}: {esc(caption_text)}">{image(asset_id, lang)}</a><figcaption>{esc(caption_text)} <span aria-hidden="true">↗</span></figcaption>{note}</figure>'


def related(lang, exclude=None):
    cards = [
        ('about', '', pick(lang, 'まずは遊び方から', 'Start with the basics'), pick(lang, '発射・反射・ボーナス。バイトの流れと操作を確認。', 'Firing, bouncing and bonuses. Meet the game and learn the controls.')),
        ('guide', 'guide/', pick(lang, 'アイテムガイド', 'Explore the item guide'), pick(lang, '食べ物・わざ・ショップの効果を、ひとつずつ。', 'Look up foods, skills and permanent shop upgrades.')),
        ('tips', 'tips/', pick(lang, 'かたちづくりのコツ', 'Find your own shape'), pick(lang, '強化を残して体型を整える。組み合わせのヒント。', 'Keep your upgrades as you reshape. Ideas for your next build.')),
    ]
    content = ''.join(f'<a class="related-card" href="{base(lang)}{path}"><span class="eyebrow">{pick(lang, "もっと楽しむ", "KEEP EXPLORING")}</span><h3>{title} <span aria-hidden="true">→</span></h3><p>{text}</p></a>' for key, path, title, text in cards if key != exclude)
    return f'<nav class="related-grid" aria-label="{pick(lang, "関連ページ", "Explore more")}">{content}</nav>'


def about(lang):
    _, overview = sections(SOURCE / f'content/overview.{lang}.md')
    _, how = sections(SOURCE / f'content/how-to-play.{lang}.md')
    story = overview[1][1]
    how_text = how[0][1]
    progression = how[1][1]
    controls = how[2][1]
    sharing = how[3][1]
    # Keep the story compact; the rest of its concepts get dedicated sections below.
    story_blocks = story.split('\n\n')
    story_html = markdown('\n\n'.join(story_blocks[:2]), lang)
    features = [
        ('ball', pick(lang, 'からだで、はね返す。', 'Your body is the paddle.'), pick(lang, 'ボールを投げて、落ちてきたら自分のからだで返球。押し寄せるネズミを撃退しよう。', 'Throw balls, catch the rebounds with your body, and bounce them back into waves of mice.')),
        ('canned-tuna', pick(lang, '食べて、かたちを変える。', 'Eat. Upgrade. Reshape.'), pick(lang, 'のびたり、ちぢんだり、ふとったり。食べ物を選ぶたび、能力も遊び方も変わる。', 'Stretch, shrink or grow wider. Every food choice changes your stats and the way you play.')),
        ('supply-box', pick(lang, '次のバイトは、もっと先へ。', 'Another shift. A little stronger.'), pick(lang, 'お給料で恒久強化を購入。補給で育つBALL Lvとともに、次の勤務へ持ち越せる。', 'Spend your pay on permanent upgrades. Raise BALL level through supplies and carry that growth into your next shift.')),
    ]
    feature_html = ''.join(f'<article class="feature-card">{image(a, lang, "")}<h3>{title}</h3><p>{text}</p></article>' for a, title, text in features)
    shape_cards = ''.join(f'<article class="shape-card">{image(a, lang)}<h3>{title}</h3><p>{text}</p></article>' for a, title, text in [
        ('michiko-square', pick(lang, 'しかく', 'Square'), pick(lang, '上面のどこで受けるかで、返球の角度が変わる。', 'Where a ball lands on the top changes its return angle.')),
        ('michiko-triangle', pick(lang, 'さんかく', 'Triangle'), pick(lang, '斜面でななめに反射。幅と高さで、斜面の傾きも変わる。', 'Reflect diagonally from the slopes. Width and height change their steepness.')),
    ])
    shape_cards += f'<article class="shape-card secret-card"><div class="secret-art" aria-hidden="true">？</div><h3>{pick(lang, "？？？", "???")}</h3><p>{pick(lang, "ゲームで見つけてね！", "Discover it in the game!")}</p></article>'
    credits = (SOURCE / f'credits/credits.{lang}.html').read_text(encoding='utf-8')
    facts = [
        (pick(lang, '制作', 'Developer'), 'YuruPuz Studio'),
        (pick(lang, 'ジャンル', 'Genre'), pick(lang, 'ボール反射アクション／成長要素のあるネズミ退治ゲーム', 'Ball-bouncing action with persistent progression')),
        (pick(lang, 'プレイ人数', 'Players'), pick(lang, '1人', 'Single player')),
        (pick(lang, '遊べる場所', 'Play on'), pick(lang, 'itch.io・ブラウザー版（Unity WebGL）', 'itch.io · Web browser (Unity WebGL)')),
        (pick(lang, '言語', 'Languages'), '日本語 / English'),
        (pick(lang, '料金', 'Price'), pick(lang, '無料。itch.ioでの寄付は任意です。', 'Free to play. Donations on itch.io are optional.')),
    ]
    fact_html = ''.join(f'<div><dt>{label}</dt><dd>{text}</dd></div>' for label, text in facts)
    body = f'''
<section class="mbos-hero" aria-labelledby="game-title">
  <div class="hero-copy"><p class="eyebrow">{pick(lang, '箱ネコの、ちょっと変わった倉庫バイト。', "A BOX-CAT'S UNUSUAL WAREHOUSE SHIFT")}</p>
    <h1 id="game-title"><span class="sr-only">{TITLE[lang]}</span>{image('logo-' + lang, lang, '', True, 'game-logo')}</h1>
    <p class="hero-tagline">{pick(lang, '食べて変わる。<br>はね返して戦う。', 'Change your shape.<br>Bounce your way through.')}</p>
    <p class="hero-description">{pick(lang, 'ボールでネズミを撃退！食べて姿が変わる、箱ネコの倉庫バイト。<br>今日のミチコは、どんなかたち？', "Bounce balls, battle mice, and choose food that changes your body.<br>What shape will Michiko clock out in today?")}</p>
    <div class="cta">{play(lang)}<a class="btn" href="#how-to-play">{pick(lang, '遊び方を見る', 'How to play')} ↓</a></div>
    <p class="hero-meta">{pick(lang, 'ブラウザーゲーム', 'BROWSER GAME')} <span>·</span> 日本語 / English <span>·</span> {pick(lang, '1人用', 'SINGLE PLAYER')}</p>
  </div><div class="hero-art">{image('cover-itch', lang, pick(lang, '倉庫でボールをはね返すミチコのキービジュアル', 'Key art of Michiko bouncing a ball in the warehouse'), True)}<span class="art-sticker">{pick(lang, 'きょうも<br>バイト日和！', 'CLOCK IN.<br>SHAPE UP!')}</span></div>
</section>
<nav class="section-nav" aria-label="{pick(lang, 'このページの内容', 'On this page')}">
  <a href="#story">{pick(lang, 'ストーリー', 'Story')}</a><a href="#features">{pick(lang, 'ゲームの特徴', 'Features')}</a><a href="#how-to-play">{pick(lang, '遊び方', 'How to play')}</a><a href="#controls">{pick(lang, '操作方法', 'Controls')}</a><a href="#mobile-controls">{pick(lang, 'スマホ操作', 'Touch controls')}</a><a href="#game-info">{pick(lang, '基本情報', 'Game info')}</a>
</nav>
<section id="story" class="story-section section-space"><div class="story-portraits">{image('michiko-square', lang)}{image('hiroko', lang)}</div><div>{heading('STORY', pick(lang, '理想のかたちを、探しに。', 'A shift toward a new shape.'))}<div class="prose">{story_html}</div></div></section>
<section id="features" class="section-space">{heading('A DIFFERENT SHAPE EVERY SHIFT', pick(lang, 'からだが変わると、戦い方も変わる。', 'A different body. A different way to play.'))}<div class="feature-grid">{feature_html}</div></section>
<section id="how-to-play" class="section-space">{heading('HOW TO PLAY', pick(lang, 'ミチコのバイト、一日の流れ。', "A day on Michiko's shift."))}<div class="how-grid"><div class="prose shift-steps">{markdown(how_text, lang)}</div>{screenshot('gameplay-reference', lang, pick(lang, 'ボールを投げて、自分のからだではね返そう。', 'Fire balls and catch the rebounds with your body.'))}</div><div class="screenshot-pair">{screenshot('upgrades-reference', lang, pick(lang, 'りんじボーナスで、3枚から強化を選ぼう。', 'Choose one of three upgrades when a bonus arrives.'))}{screenshot('shop-reference', lang, pick(lang, 'お給料で、次の勤務にも残る強化を。', 'Spend your pay on upgrades that last beyond this shift.'))}</div></section>
<section id="shapes" class="section-space shape-section">{heading('FIND YOUR SHAPE', pick(lang, 'しかく？ さんかく？ それとも……', 'Square? Triangle? Or…'), pick(lang, '幅と高さに、輪郭も組み合わせて。扱いやすいからだを探してみよう。', 'Combine width, height and outline to find a body that suits you.'))}<div class="shape-grid">{shape_cards}</div><p class="small-note">{pick(lang, 'さんかく中は通常の被ダメージが15%増加します。形を変えると、前の形状専用の補正は解除されます。', 'Triangle takes 15% more ordinary damage. Changing shape replaces the previous shape-specific modifiers.')}</p></section>

<section id="controls" class="section-space">{heading('CONTROLS', pick(lang, '操作方法', 'Make yourself at home.'))}<div class="prose control-panel">{markdown(controls, lang)}</div></section>
{mobile_controls_block(lang)}
<section id="progression" class="section-space progression-grid"><div>{heading('GROW BETWEEN SHIFTS', pick(lang, '今回の強化。次へ残る成長。', 'Build this run. Grow between runs.'))}<div class="prose">{markdown(progression, lang)}</div></div><div class="growth-note"><span class="eyebrow">{pick(lang, 'かたちづくりのヒント', 'A SHAPING TIP')}</span><h3>{pick(lang, '体型を整えても、育てた強さは残せる。', 'Reshape your body. Keep your strength.')}</h3><p>{pick(lang, 'ささみで玉の威力を上げたあと、にぼしで幅を調整。玉の威力と回収範囲の強化を残しながら、動きやすさも整えられます。', 'Build attack with Chicken Strip, then manage width with Dried Sardine. Attack and pickup-range gains remain while you improve movement speed.')}</p><a class="text-link" href="{base(lang)}tips/">{pick(lang, '組み合わせのコツを読む', 'Explore shaping tips')} →</a></div></section>
<section id="share" class="section-space"><div class="share-grid">{screenshot('result-test', lang, pick(lang, '勤務終了。今回のミチコと、きゅうよ明細。', "Clock out with this shift's final form and pay slip."))}<div>{heading('CLOCK OUT & SHARE', pick(lang, '今日のミチコを、見せてみよう。', "Share today's Michiko."))}<div class="prose">{markdown(sharing, lang)}</div></div></div></section>
{related(lang, 'about')}
<section id="game-info" class="section-space info-grid"><div>{heading('GAME INFO', pick(lang, 'ゲーム情報', 'Game information'))}<dl class="game-facts">{fact_html}</dl></div><div class="credits-panel">{credits}<p class="small-note">{pick(lang, '上記はゲーム内で使用している素材のクレジットです。', 'These credits describe assets used in the game.')}</p></div></section>
<section class="play-banner"><div><p class="eyebrow">YOUR NEXT SHIFT</p><h2>{pick(lang, 'さあ、理想のかたちを探しに。', 'Your next shape starts here.')}</h2></div>{play(lang)}</section>
'''
    return document(lang, 'about', TITLE[lang], pick(lang, 'ボールでネズミを撃退！食べて姿が変わる、箱ネコの倉庫バイト。ゲーム紹介・遊び方・操作方法。itch.ioで無料で遊べます。', "Bounce balls, battle mice, and change shape on a box-cat's warehouse shift. Meet the game, learn the controls, and play free on itch.io."), body)


SHORT = {
    'canned-tuna': ('背が少し高くなり、クリティカル率と最大HPがアップ。', 'Become slightly taller, with more critical chance and Max HP.'),
    'cat-grass': ('背が少し低くなり、動きやすく。', 'Become slightly shorter and move faster.'),
    'chicken-strip': ('幅と回収範囲が少し広がり、玉の威力もアップ。移動速度はダウン。', 'Become slightly wider, with more pickup range and attack power. Move more slowly.'),
    'dried-sardine': ('幅が少し狭まり、移動も玉も速く。', 'Become slightly narrower, with more movement and ball speed.'),
    'fish-cake': ('寸法を変えずに、かたさと最大HPをプラス。', 'Gain Hardness and Max HP without changing dimensions.'),
    'pudding': ('玉の速度とクリティカル率をアップし、HPを回復。かたさはダウン。', 'Boost ball speed and critical chance, and recover HP. Hardness drops.'),
    'claw-sharpen': ('一度に投げるボールが増える。発射した分の弾数を消費。', 'Fire more balls at once. Each fired ball uses ammo.'),
    'phantom-michiko': ('落ちたボールを救う、頼れる分身。', 'Add a phantom to rescue balls you miss.'),
    'cat-punch': ('タイミングを合わせてパリィ。成功で強化、空振りには注意。', 'Time a parry to boost a ball. Watch out for whiffs.'),
    'cheese': ('さんかくへ変身。斜面でボールをはね返す。', 'Become a triangle and reflect balls off your slopes.'),
    'tuna-cubes': ('しかくへ戻り、前の形状専用の補正を解除。', 'Return to square and remove the previous shape-specific modifiers.'),
    'premium-canned-tuna': ('猫缶3回分。背が大きく伸び、クリティカル率・最大HPがアップ。', 'Three picks of Canned Tuna. Become noticeably taller, with more critical chance and Max HP.'),
    'matatabi': ('猫草3回分。背が大きく縮み、動きやすく。', 'Three picks of Cat Grass. Become noticeably shorter, with more movement speed.'),
    'gourmet-chicken-strip': ('ささみ3回分。幅と回収範囲が大きく広がり、玉の威力もアップ。移動速度はダウン。', 'Three picks of Chicken Strip. Become noticeably wider, with more pickup range and attack power, but less movement speed.'),
    'large-dried-sardine-bag': ('にぼし3回分。幅が大きく狭まり、移動も玉も速く。', 'Three picks of Dried Sardine. Become noticeably narrower, with more movement and ball speed.'),
    'rich-pudding': ('プリン3回分。玉とクリティカル率を強化し、HPを回復。', 'Three picks of Pudding: ball speed, critical chance and healing.'),
    'extra-thick-chikuwa': ('ちくわ3回分。寸法を変えずに耐久を育てる。', 'Three picks of Fish Cake. Build durability without reshaping.'),
    'shop-ammo': ('次の勤務の、最初のボールを増やす。', 'Start the next shift with more balls.'),
    'shop-fire-rate': ('ボールを投げる間隔を短くする。', 'Shorten the interval between shots.'),
    'shop-max-hp': ('最大HPを増やして、バイトを支える。', 'Raise Max HP for your next shift.'),
    'shop-pickup': ('購入するたびに、ボールやちょうネクタイの回収範囲が広がる。', 'Pickup range for balls and bow ties increases with each purchase.'),
    'shop-aim': ('ねらえる角度を広げる。', 'Widen your aiming angles.'),
    'shop-supply-speed': ('定期的なボール補給を、もっと早く。', 'Receive regular ball supplies sooner.'),
    'shop-critical-power': ('クリティカルを、もっと強く。', 'Make critical hits more powerful.'),
    'shop-hardness': ('かたさを増やし、受けるダメージを抑える。', 'Raise Hardness to reduce incoming damage.'),
    'shop-experience': ('ちょうネクタイで、ボーナスゲージが多くたまる。', 'Fill the bonus gauge faster with each bow tie.'),
    'shop-start-pass': ('W17から始める選択肢を追加。', 'Add the option to start at W17.'),
}
CATEGORIES = {
    'body': ('体型の食べ物', 'Body foods', '幅・高さと能力を、一緒に育てる。', 'Build your dimensions and stats together.'),
    'skill': ('わざ', 'Skills', 'できたからだに、新しい戦い方を。', 'Add ways to fight with the body you have built.'),
    'shape': ('形を変える食べ物', 'Shape foods', '輪郭を変えて、反射を変える。', 'Change your outline and the way balls bounce.'),
    'premium': ('上位おやつ', 'Premium snacks', 'W9以降に登場することがある、普通の食べ物3回分のおやつ。', 'May appear from W9 onward. Each counts as three picks of a regular food.'),
    'shop': ('恒久ショップ', 'Permanent shop', 'お給料で購入。次の勤務にも残る強化。', 'Buy with your pay and carry the upgrades into your next shift.'),
}


def item_card(item, lang):
    if item['is_secret']:
        # Deliberately do not render any other fields, including the generic source ID.
        return f'<article class="item-card secret-card" id="mystery-food" data-item><div class="item-card-head"><div class="secret-icon" aria-hidden="true">？</div><div><p class="item-kind">{pick(lang, "ゲームの中のお楽しみ", "A MYSTERY TO DISCOVER")}</p><h3>{pick(lang, "？？？", "???")}</h3></div></div><p>{pick(lang, "ゲームで見つけてね！", "Discover it in the game!")}</p></article>'
    item_id = item['id']
    duration = {
        'current_run': pick(lang, 'その勤務中', 'This shift'),
        'while_in_shape': pick(lang, 'その形の間', 'While in this shape'),
        'permanent': pick(lang, '次の勤務にも残る', 'Carries over'),
    }[item['duration']]
    detail_text = display_description(item, lang)
    acquisition = item['acquisition'][lang]
    more = ''
    if item.get('max_level'):
        more += f'<p>{pick(lang, "最大レベル", "Maximum level")}: {item["max_level"]}</p>'
    for field in ('stacking', 'notes'):
        if item.get(field):
            more += f'<p>{esc(item[field][lang])}</p>'
    return f'''<article class="item-card" id="{item_id}" data-item>
      <div class="item-card-head">{image(item_id, lang, '')}<div><p class="item-kind">{duration}</p><h3>{esc(item['name'][lang])}</h3></div></div>
      <p class="item-short">{SHORT[item_id][0 if lang == 'ja' else 1]}</p>
      <details class="item-details"><summary>{pick(lang, '効果・数値を見る', 'Effects & details')}</summary><div><p>{esc(detail_text)}</p><p class="acquisition"><strong>{pick(lang, '入手・解放', 'Availability')}</strong><br>{esc(acquisition)}</p>{more}</div></details>
    </article>'''


def guide(lang):
    category_nav = ''.join(f'<a href="#category-{key}">{values[0 if lang == "ja" else 1]} <span>{sum(i["category"] == key for i in CATALOGUE)}</span></a>' for key, values in CATEGORIES.items())
    groups = []
    for index, (key, values) in enumerate(CATEGORIES.items(), 1):
        normal = [i for i in CATALOGUE if i['category'] == key and i['publication_status'] != 'advanced']
        advanced = [i for i in CATALOGUE if i['category'] == key and i['publication_status'] == 'advanced']
        extra = ''
        if advanced:
            extra = f'<details class="advanced-items"><summary>{pick(lang, "もっと先の勤務へ：攻略の詳細", "Later shifts: advanced details")}</summary><div class="item-grid">' + ''.join(item_card(i, lang) for i in advanced) + '</div></details>'
        groups.append(f'<section id="category-{key}" class="catalogue-group section-space" data-category>{heading(f"ITEM GUIDE / {index:02}", values[0 if lang == "ja" else 1], values[2 if lang == "ja" else 3])}<div class="item-grid">' + ''.join(item_card(i, lang) for i in normal) + f'</div>{extra}</section>')
    rules = pick(lang,
        '<p><strong>勤務中の強化と、恒久強化は別です。</strong>食べ物・わざは次の勤務で取り直し。形状専用の補正は形を変えると解除され、取り直しで累積しません。ショップの購入状況とBALL Lvは次の勤務にも残ります。</p><p>体型の変化は、その勤務でその食べ物を初めて選ぶときだけ控えめです。横幅・身長には上下限があり、超えた分は保持されません。反対方向の食べ物を取ると、その時点の寸法から変化します。1つずつ選んでも、元の寸法に戻るとは限りません。</p><p>上位おやつは通常版3回取得分。初回補正と取得ごとの上下限を適用するため、現在の体型が3倍になる意味ではありません。最大HPが増えると、増加分だけ現在HPも増えます。プリンの回復は取得時だけです。</p><p><strong>係数・確率について：</strong>速度係数への加算と、現在速度への乗算は異なります。クリティカル率の「+3ポイント」は確率への加算です。かたさの数値は、そのままダメージ軽減率を表しません。</p><p>ショップの発射間隔・定期補給間隔の短縮は複利です。補給速度の強化は緊急補給の間隔を変えません。</p>',
        '<p><strong>Run upgrades and permanent progression are separate.</strong> Rebuild food and skills each shift. Shape-specific modifiers are replaced when changing shape; they do not stack by switching back and forth. Shop purchases and BALL level carry over.</p><p>The first body-size change for each food is smaller within that shift. Width and height have lower and upper limits. Changes beyond those limits are not stored. An opposing food changes the dimensions from their current values. One pick of each opposing food will not necessarily restore your starting dimensions.</p><p>Premium snacks count as three regular picks, including first-pick adjustments and per-pick dimension limits. They do not triple your current body size. Increasing Max HP also increases current HP by the same amount. Pudding heals only when picked.</p><p><strong>Coefficients and probabilities:</strong> Adding to a speed coefficient is not the same as multiplying current speed. Critical chance gains are percentage points. Hardness is a stat, not a direct damage-reduction percentage.</p><p>Shop reductions to firing and regular-supply intervals compound. Supply-speed upgrades do not change emergency supplies.</p>')
    body = f'''
<section class="page-intro"><div><p class="eyebrow">MICHIKO'S ITEM GUIDE <span class="version-tag">v1.0.0</span></p><h1>{pick(lang, '今日のミチコを、<br>つくるもの。', "What's in your<br>next bonus?")}</h1><p>{pick(lang, '食べ物、わざ、ショップ。効果を見比べて、次の1枚を選ぶヒントに。', 'Foods, skills and shop upgrades. Compare effects and plan your next choice.')}</p></div><div class="intro-icons" aria-hidden="true">{image('canned-tuna', lang, '')}{image('chicken-strip', lang, '')}{image('cat-punch', lang, '')}</div></section>
<div class="guide-note"><strong>{pick(lang, '強化が続く範囲をチェック。', 'Check how long an upgrade lasts.')}</strong><p>{pick(lang, '「その勤務中」「その形の間」「次の勤務にも残る」を各項目に表示しています。詳しい数値は、カードの「効果・数値を見る」から確認できます。', 'Cards show whether an effect lasts for this shift, the current shape, or future shifts. Open “Effects & details” for the numbers.')}</p></div>
<nav class="category-nav" aria-label="{pick(lang, 'アイテムの分類', 'Item categories')}">{category_nav}</nav>
<div class="guide-search" data-search-panel hidden><label for="item-search">{pick(lang, 'アイテムを探す', 'Find an item')}</label><div class="search-row"><input id="item-search" type="search" placeholder="{pick(lang, '名前・効果で検索（例：玉の威力）', 'Search names and effects (e.g. ball speed)')}" autocomplete="off"><button type="button" class="btn" data-clear-search>{pick(lang, 'クリア', 'Clear')}</button></div><p data-search-status role="status" aria-live="polite" aria-atomic="true"></p></div>
{''.join(groups)}
<p class="empty-search" data-empty-search hidden>{pick(lang, '見つかりませんでした。別の名前や効果で探してみてください。', 'No items found. Try another name or effect.')}</p>
<section id="effect-notes" class="section-space effect-notes">{heading('READING THE DETAILS', pick(lang, '効果の読み方', 'A few details behind the numbers'))}<div class="prose">{rules}</div></section>


{related(lang, 'guide')}
<section class="play-banner"><div><p class="eyebrow">PUT YOUR IDEAS TO WORK</p><h2>{pick(lang, '次のバイトで、試してみよう。', 'Try a new choice next shift.')}</h2></div>{play(lang)}</section>
'''
    return document(lang, 'guide', pick(lang, 'アイテムガイド | ' + TITLE[lang], 'Item guide | ' + TITLE[lang]), pick(lang, 'ミチコの食べ物・わざ・形状・上位おやつ・恒久ショップを分類別に紹介。効果、数値、持続範囲を確認できます。', 'Compare body foods, skills, shapes, premium snacks and permanent shop upgrades. Look up effects, numbers and how long each upgrade lasts.'), body)


def shaping_example(lang):
    return f'''<aside class="shaping-example" aria-labelledby="example-title"><div><p class="eyebrow">{pick(lang, 'たとえば、こんな選び方。', 'ONE WAY TO RESHAPE')}</p><h2 id="example-title">{pick(lang, '幅を整えても、<br>玉の威力の強化は残る。', 'Manage your width.<br>Keep your attack upgrade.')}</h2><p>{pick(lang, 'ささみで玉の威力と回収範囲を育てたあと、にぼしで幅を狭める。先に得た玉の威力と回収範囲の強化は消えません。', 'Gain attack and pickup range with Chicken Strip, then narrow your body with Dried Sardine. Those earlier attack and pickup-range gains remain.')}</p><p class="small-note">{pick(lang, '初回補正と上下限があるため、元の寸法にぴったり戻るとは限りません。', 'First-pick adjustments and size limits mean your dimensions will not necessarily return exactly to their starting values.')}</p></div><div class="food-combo"><a href="{base(lang)}guide/#chicken-strip">{image('chicken-strip', lang, '')}<strong>{pick(lang, 'ささみ', 'Chicken Strip')}</strong><span>{pick(lang, '玉の威力・回収範囲 ＋', 'Attack & pickup range +')}</span></a><span class="combo-arrow" aria-hidden="true">→</span><a href="{base(lang)}guide/#dried-sardine">{image('dried-sardine', lang, '')}<strong>{pick(lang, 'にぼし', 'Dried Sardine')}</strong><span>{pick(lang, '幅を狭める', 'Narrow your body')}</span></a></div></aside>'''


def tips(lang):
    intro, content = sections(TIPS / f'tips.{lang}.md')
    title = pick(lang, 'かたちを変えて、<br>強くなるコツ。', 'Shape your body.<br>Build your strength.')
    first_heading, first_content = content[0]
    topic_list = content[1:8]
    toc_links = ''.join(f'<a href="#tip-{i:02}"><span>{i:02}</span>{esc(re.sub(r"^\d+[\s　—]+", "", h))}</a>' for i, (h, _) in enumerate(topic_list, 1))
    topics = []
    for i, (h, text) in enumerate(topic_list, 1):
        title_text = re.sub(r'^\d+[\s　—]+', '', h)
        topics.append(f'<section class="article-section" id="tip-{i:02}"><p class="eyebrow">SHAPING TIP / {i:02}</p><h2>{esc(title_text)}</h2><div class="prose">{markdown(text, lang, True)}</div></section>')
    last_heading, last_text = content[8]
    body = f'''
<section class="page-intro tips-intro"><div><p class="eyebrow">SHAPING TIPS <span class="version-tag">v1.0.0</span></p><h1>{title}</h1><p>{pick(lang, '食べてからだを変え、そのからだで戦う。<br>自分の扱いやすいかたちへ近づくための、7つのヒント。', 'Eat to change your body. Fight with the body you build.<br>Seven ideas for finding a shape that works for you.')}</p></div><div class="intro-shapes" aria-hidden="true">{image('michiko-square', lang, '')}<span>→</span>{image('michiko-triangle', lang, '')}</div></section>
<div class="tips-lead prose">{markdown(intro, lang)}</div>
<section class="first-ideas">{heading('START HERE', esc(first_heading))}<div class="prose">{markdown(first_content, lang, True)}</div></section>
{shaping_example(lang)}
<div class="reading-layout"><aside class="reading-toc"><nav aria-label="{pick(lang, '攻略ヒントの目次', 'Shaping tips contents')}"><p class="eyebrow">{pick(lang, '7つのヒント', 'SEVEN SHAPING TIPS')}</p>{toc_links}<a href="#supporting-growth">{pick(lang, '成長の土台について', 'Growth between shifts')}</a></nav></aside><article class="tips-article">{''.join(topics)}<section class="article-section" id="supporting-growth"><p class="eyebrow">BETWEEN SHIFTS</p><h2>{esc(last_heading)}</h2><div class="prose">{markdown(last_text, lang, True)}</div><a class="text-link" href="{base(lang)}#how-to-play">{pick(lang, '遊び方・成長の流れを確認する', 'Revisit the basics and progression')} →</a></section></article></div>
{related(lang, 'tips')}
<section class="play-banner"><div><p class="eyebrow">MAKE IT YOUR OWN</p><h2>{pick(lang, '次は、どんなミチコにしよう？', 'What will you build next?')}</h2></div>{play(lang)}</section>
'''
    return document(lang, 'tips', pick(lang, 'かたちづくりの攻略ヒント | ' + TITLE[lang], 'Shaping tips | ' + TITLE[lang]), pick(lang, '食べ物で体型と能力を組み立てる7つの攻略ヒント。強化を残して体型を整える考え方、食べ物比較、組み合わせ例を紹介します。', 'Seven tips for combining food, body shape and upgrades. Keep your strength while reshaping, compare foods and explore example builds.'), body)


def main():
    catalogue_by_id = {item['id']: item for item in CATALOGUE}
    for item_id, override in DISPLAY_OVERRIDES.items():
        item = catalogue_by_id[item_id]
        if item['is_secret'] or item['category'] != override['category']:
            raise ValueError(f'Display override does not match a public item: {item_id}')
    # Copy only manifest-listed web images. Do not copy originals or source metadata.
    for asset in ASSETS.values():
        # The supplied latest cover is a maintained site asset, not the older doc image.
        if asset['id'] == 'cover-itch':
            continue
        relative = Path(asset['path']).relative_to('images/web')
        target = ROOT / 'assets/mbos' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE / asset['path'], target)
    for lang in ('en', 'ja'):
        prefix = ROOT / ('jp/mbos' if lang == 'ja' else 'mbos')
        for relative, render in (('index.html', about), ('guide/index.html', guide), ('tips/index.html', tips)):
            path = prefix / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render(lang), encoding='utf-8', newline='\n')
            print(path.relative_to(ROOT))
    print(f'Copied {len(ASSETS) - 1} source images; kept the localized site covers and English screenshots. No source manifests or catalogue JSON are published.')


if __name__ == '__main__':
    main()
