#!/usr/bin/env python3
"""Oyunu kaynak repodan www/'ye kopyalar ve uygulamaya uyarlar.
Kullanım: python3 scripts/build_www.py [kaynak_oyun_klasörü]   (varsayılan ../mucid)
- yazı tipleri uygulamaya gömülür (internetsiz açılır)
- web'e özel parçalar (manifest, ikon linkleri, service worker) çıkarılır
- src/native.js, ios-config.json'daki reklam kimlikleriyle www/native.js olarak derlenir"""
import json, os, re, shutil, subprocess, sys, urllib.request
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, '..', 'mucid'))
W = os.path.join(R, 'www')
cfg = json.load(open(os.path.join(R, 'ios-config.json')))
shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
PAGES = ['index.html', 'en.html']  # Türkçe ve İngilizce sürüm
s = open(os.path.join(SRC, 'index.html'), encoding='utf-8').read()

shutil.copy(os.path.join(R, 'res', 'sessiz.mp3'), os.path.join(W, 'sessiz.mp3'))
shutil.copy(os.path.join(SRC, 'muzik.mp3'), os.path.join(W, 'muzik.mp3'))

# yazı tipleri
m = re.search(r'<link rel="stylesheet" href="(https://fonts\.googleapis\.com/css2\?[^"]+)">', s); assert m, 'font'
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
css = urllib.request.urlopen(urllib.request.Request(m.group(1).replace('&amp;', '&'), headers={'User-Agent': UA})).read().decode()
os.makedirs(os.path.join(W, 'fonts'))
def grab(u):
    name = re.sub(r'[^a-zA-Z0-9._-]', '_', u.split('/s/')[-1])
    data = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA})).read()
    open(os.path.join(W, 'fonts', name), 'wb').write(data)
    return 'url(' + name + ')'
css = re.sub(r'url\((https://fonts\.gstatic\.com/[^)]+)\)', lambda mm: grab(mm.group(1)), css)
open(os.path.join(W, 'fonts', 'fonts.css'), 'w').write(css)

FONT_LINK = m.group(0)
def adapt(s):
    assert 'const ALL_OPEN = false;' in s, 'bölüm kilidi açık kalmış (ALL_OPEN)'
    s = s.replace(FONT_LINK, '<link rel="stylesheet" href="fonts/fonts.css">')
    s = re.sub(r'<link rel="preconnect" href="https://fonts\.googleapis\.com">\n?', '', s)
    # web'e özel parçalar
    for pat in (r'<link rel="manifest"[^>]*>\n?', r'<link rel="icon"[^>]*>\n?', r'<link rel="apple-touch-icon"[^>]*>\n?',
                r'<meta property="og:[^>]*>\n?'):
        s = re.sub(pat, '', s)
    s, n = re.subn(r"/\* kendi sitesinde: ana ekrana eklenebilir ve internetsiz açılır \*/\nif \('serviceWorker' in navigator.*?\n}\n", '', s, flags=re.S)
    assert n == 1, 'service worker'
    assert 'fonts.googleapis' not in s and 'serviceWorker' not in s

    # uygulama köprüsü
    s = s.replace('</head>', '<script src="native.js"></script>\n</head>', 1)
    return s
for pg in PAGES:
    src = open(os.path.join(SRC, pg), encoding='utf-8').read()
    open(os.path.join(W, pg), 'w', encoding='utf-8').write(adapt(src))
subprocess.run([os.path.join(R, 'node_modules', '.bin', 'esbuild'), os.path.join(R, 'src', 'native.js'), '--bundle',
                '--minify', '--format=iife', '--target=safari15', '--outfile=' + os.path.join(W, 'native.js'),
                '--define:__REWARD_ID__=' + json.dumps(cfg['rewardedId']),
                '--define:__AD_TEST__=' + ('true' if cfg.get('adTest') else 'false')], check=True)
print('www hazır ·', 'TEST reklamları' if cfg.get('adTest') else 'GERÇEK reklamlar', '·', cfg['rewardedId'])
