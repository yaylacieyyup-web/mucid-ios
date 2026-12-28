import glob, hashlib, json, os, sys, requests


def run(g):
    api = g['api']; ROOT = g['ROOT']
    M = json.load(open(os.path.join(ROOT, 'magaza', 'tr.json')))
    a = g['app'](); aid = a['id']
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    # 1) içerik hakları: üçüncü taraf içerik yok
    api('PATCH', f'/v1/apps/{aid}', {'data': {'type': 'apps', 'id': aid, 'attributes': {'contentRightsDeclaration': 'DOES_NOT_USE_THIRD_PARTY_CONTENT'}}}, soft=True); print('OK haklar')
    # 2) uygulama bilgisi: alt başlık, gizlilik, kategori
    info = [i for i in api('GET', f'/v1/apps/{aid}/appInfos')['data'] if i['attributes']['state'] != 'READY_FOR_DISTRIBUTION'][0]; iid = info['id']
    for l in api('GET', f'/v1/appInfos/{iid}/appInfoLocalizations')['data']:
        if l['attributes']['locale'] == 'tr':
            api('PATCH', f'/v1/appInfoLocalizations/{l["id"]}', {'data': {'type': 'appInfoLocalizations', 'id': l['id'], 'attributes': {'subtitle': M['subtitle'], 'privacyPolicyUrl': M['privacyPolicyUrl']}}}); print('OK altbaslik+gizlilik')
    kategori(api, iid)
    # 3) yaş derecesi: tek istekte bütün sorular
    yas(api, iid)
    # 4) sürüm: metinler, telif, build
    ver = [v for v in api('GET', f'/v1/apps/{aid}/appStoreVersions')['data'] if v['attributes']['appStoreState'] in ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED')][0]; vid = ver['id']
    api('PATCH', f'/v1/appStoreVersions/{vid}', {'data': {'type': 'appStoreVersions', 'id': vid, 'attributes': {'copyright': M['copyright']}}}); print('OK telif')
    loc = [l for l in api('GET', f'/v1/appStoreVersions/{vid}/appStoreVersionLocalizations')['data'] if l['attributes']['locale'] == 'tr'][0]; lid = loc['id']
    api('PATCH', f'/v1/appStoreVersionLocalizations/{lid}', {'data': {'type': 'appStoreVersionLocalizations', 'id': lid, 'attributes': {k: M[k] for k in ('description', 'keywords', 'promotionalText', 'supportUrl', 'marketingUrl')}}}); print('OK metinler')
    bs = api('GET', f'/v1/builds?filter[app]={aid}&filter[processingState]=VALID&sort=-uploadedDate&limit=1')['data']
    if bs:
        api('PATCH', f'/v1/appStoreVersions/{vid}/relationships/build', {'data': {'type': 'builds', 'id': bs[0]['id']}}); print('OK build', bs[0]['attributes']['version'])
    # 5) inceleme notu (iletişim bilgisini kullanıcı girer)
    note = ('Mucid bir bulmaca oyunudur; hesap yoktur, demo hesabı gerekmez. Tüm bölümler sırayla açılır. '
            'Ödüllü reklamlar yalnızca oyuncu isterse gösterilir (can). Reklam izin ayarları ana menüde Gizlilik ayarları altındadır. / '
            'Mucid is a puzzle game with no accounts, so no demo account is needed. Levels unlock in order. '
            'Rewarded ads are shown only when the player chooses (extra lives). Ad consent options: main menu > Gizlilik ayarları.')
    rd = api('GET', f'/v1/appStoreVersions/{vid}/appStoreReviewDetail', soft=True)
    if rd and rd.get('data'):
        api('PATCH', f'/v1/appStoreReviewDetails/{rd["data"]["id"]}', {'data': {'type': 'appStoreReviewDetails', 'id': rd['data']['id'], 'attributes': {'notes': note, 'demoAccountRequired': False}}})
    else:
        api('POST', '/v1/appStoreReviewDetails', {'data': {'type': 'appStoreReviewDetails', 'attributes': {'notes': note, 'demoAccountRequired': False}, 'relationships': {'appStoreVersion': rel('appStoreVersions', vid)}}})
    print('OK inceleme notu')
    # 6) ekran görüntüleri (6.9")
    sets = api('GET', f'/v1/appStoreVersionLocalizations/{lid}/appScreenshotSets')['data']
    st = [s for s in sets if s['attributes']['screenshotDisplayType'] == 'APP_IPHONE_67']
    if st:
        sid = st[0]['id']
    else:
        sid = api('POST', '/v1/appScreenshotSets', {'data': {'type': 'appScreenshotSets', 'attributes': {'screenshotDisplayType': 'APP_IPHONE_67'}, 'relationships': {'appStoreVersionLocalization': rel('appStoreVersionLocalizations', lid)}}})['data']['id']
    for old in api('GET', f'/v1/appScreenshotSets/{sid}/appScreenshots')['data']:
        api('DELETE', f'/v1/appScreenshots/{old["id"]}')
    for f in sorted(glob.glob(os.path.join(ROOT, 'magaza', 'ekran-*.png'))):
        b = open(f, 'rb').read()
        r = api('POST', '/v1/appScreenshots', {'data': {'type': 'appScreenshots', 'attributes': {'fileName': os.path.basename(f), 'fileSize': len(b)}, 'relationships': {'appScreenshotSet': rel('appScreenshotSets', sid)}}})['data']
        for op in r['attributes']['uploadOperations']:
            h = {x['name']: x['value'] for x in op['requestHeaders']}
            u = requests.request(op['method'], op['url'], headers=h, data=b[op['offset']:op['offset'] + op['length']]); u.raise_for_status()
        api('PATCH', f'/v1/appScreenshots/{r["id"]}', {'data': {'type': 'appScreenshots', 'id': r['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(b).hexdigest()}}})
        print('OK ekran', os.path.basename(f))
    # 7) fiyat: ücretsiz
    pts = api('GET', f'/v1/apps/{aid}/appPricePoints?filter[territory]=USA&limit=200')['data']
    free = [p for p in pts if float(p['attributes']['customerPrice']) == 0]
    if free:
        r = api('POST', '/v1/appPriceSchedules', {'data': {'type': 'appPriceSchedules', 'relationships': {'app': rel('apps', aid), 'baseTerritory': rel('territories', 'USA'), 'manualPrices': {'data': [{'type': 'appPrices', 'id': '${p0}'}]}}},
                                                  'included': [{'type': 'appPrices', 'id': '${p0}', 'attributes': {'startDate': None}, 'relationships': {'appPricePoint': rel('appPricePoints', free[0]['id'])}}]}, soft=True)
        print('OK fiyat ucretsiz' if r is not None else '?? fiyat')
    # 8) satış ülkeleri: hepsi
    ter = []; nxt = '/v1/territories?limit=200'
    while nxt:
        j = api('GET', nxt); ter += [t['id'] for t in j['data']]; nxt = j.get('links', {}).get('next')
    inc = [{'type': 'territoryAvailabilities', 'id': '${t%d}' % i, 'attributes': {'available': True, 'releaseDate': None, 'preOrderEnabled': False}, 'relationships': {'territory': rel('territories', t)}} for i, t in enumerate(ter)]
    r = api('POST', '/v2/appAvailabilities', {'data': {'type': 'appAvailabilities', 'attributes': {'availableInNewTerritories': True}, 'relationships': {'app': rel('apps', aid), 'territoryAvailabilities': {'data': [{'type': 'territoryAvailabilities', 'id': x['id']} for x in inc]}}}, 'included': inc}, soft=True)
    print('OK ulkeler', len(ter) if r is not None else '??')
    print('BITTI')


STR = ['alcoholTobaccoOrDrugUseOrReferences', 'contests', 'gamblingSimulated', 'gunsOrOtherWeapons', 'medicalOrTreatmentInformation',
       'profanityOrCrudeHumor', 'sexualContentGraphicAndNudity', 'sexualContentOrNudity', 'horrorOrFearThemes', 'matureOrSuggestiveThemes',
       'violenceCartoonOrFantasy', 'violenceRealisticProlongedGraphicOrSadistic', 'violenceRealistic']
BOOL = ['datingAndRelationships', 'gambling', 'healthOrWellnessTopics', 'lootBox', 'messagingAndChat', 'parentalControls', 'ageAssurance',
        'sharedLocation', 'socialMedia', 'socialMediaAgeRestricted', 'unrestrictedWebAccess', 'userGeneratedContent']


def kategori(api, iid):
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    r = api('PATCH', f'/v1/appInfos/{iid}', {'data': {'type': 'appInfos', 'id': iid, 'relationships': {'primaryCategory': rel('appCategories', 'GAMES'), 'primarySubcategoryOne': rel('appCategories', 'GAMES_PUZZLE'), 'primarySubcategoryTwo': rel('appCategories', 'GAMES_CASUAL')}}}, soft=True)
    print('OK kategori' if r is not None else '?? kategori')


def yas(api, iid):
    arid = api('GET', f'/v1/appInfos/{iid}/ageRatingDeclaration')['data']['id']
    at = {k: 'NONE' for k in STR}; at.update({k: False for k in BOOL}); at['advertising'] = True
    r = api('PATCH', f'/v1/ageRatingDeclarations/{arid}', {'data': {'type': 'ageRatingDeclarations', 'id': arid, 'attributes': at}}, soft=True)
    if r is None:
        at.pop('socialMediaAgeRestricted')
        r = api('PATCH', f'/v1/ageRatingDeclarations/{arid}', {'data': {'type': 'ageRatingDeclarations', 'id': arid, 'attributes': at}}, soft=True)
    print('OK yas derecesi' if r is not None else '?? yas derecesi')


def duzelt(g):
    api = g['api']; aid = g['app']()['id']
    iid = [i for i in api('GET', f'/v1/apps/{aid}/appInfos')['data'] if i['attributes']['state'] != 'READY_FOR_DISTRIBUTION'][0]['id']
    kategori(api, iid); yas(api, iid)
    i = api('GET', f'/v1/appInfos/{iid}')['data']['attributes']; print('YAS', i.get('appStoreAgeRating'))
    print('BITTI')


def cin(g):
    api = g['api']; aid = g['app']()['id']
    av = api('GET', f'/v1/apps/{aid}/appAvailabilityV2')['data']['id']
    nxt = f'/v2/appAvailabilities/{av}/territoryAvailabilities?include=territory&limit=200'
    hit = None
    while nxt:
        j = api('GET', nxt)
        for t in j['data']:
            if t['relationships']['territory']['data']['id'] == 'CHN':
                hit = t
        nxt = j.get('links', {}).get('next')
    if not hit:
        print('?? CHN bulunamadi'); return
    api('PATCH', f'/v1/territoryAvailabilities/{hit["id"]}', {'data': {'type': 'territoryAvailabilities', 'id': hit['id'], 'attributes': {'available': False}}})
    print('OK Cin kaldirildi'); print('BITTI')


def notlar(g):
    api = g['api']; ROOT = g['ROOT']; aid = g['app']()['id']
    t = open(os.path.join(ROOT, 'magaza', 'inceleme.txt')).read().replace('{VIDEO}', os.environ.get('VIDEO', '').strip() or 'attached to the reply message').strip()
    vid = [v for v in api('GET', f'/v1/apps/{aid}/appStoreVersions')['data'] if v['attributes']['versionString'] == '1.0'][0]['id']
    rd = api('GET', f'/v1/appStoreVersions/{vid}/appStoreReviewDetail')['data']
    api('PATCH', f'/v1/appStoreReviewDetails/{rd["id"]}', {'data': {'type': 'appStoreReviewDetails', 'id': rd['id'], 'attributes': {'notes': t[:4000]}}})
    print('OK notlar', len(t)); print('BITTI')


def yeniden(g):
    api = g['api']; aid = g['app']()['id']
    subs = api('GET', f'/v1/reviewSubmissions?filter[app]={aid}&filter[platform]=IOS&limit=10')['data']
    for s in subs:
        print('SUB', s['id'], s['attributes'].get('state'))
    s = [x for x in subs if x['attributes'].get('state') == 'UNRESOLVED_ISSUES']
    if not s:
        print('?? cozulmemis basvuru yok'); return
    sid = s[0]['id']
    for it in api('GET', f'/v1/reviewSubmissions/{sid}/items')['data']:
        print('ITEM', it['id'], it['attributes'])
        if not it['attributes'].get('resolved'):
            r = api('PATCH', f'/v1/reviewSubmissionItems/{it["id"]}', {'data': {'type': 'reviewSubmissionItems', 'id': it['id'], 'attributes': {'resolved': True}}}, soft=True)
            print('OK cozuldu' if r is not None else '?? cozuldu isaretlenemedi')
    r = api('PATCH', f'/v1/reviewSubmissions/{sid}', {'data': {'type': 'reviewSubmissions', 'id': sid, 'attributes': {'submitted': True}}}, soft=True)
    print('OK yeniden gonderildi' if r is not None else '?? gonderilemedi')
    for x in api('GET', f'/v1/reviewSubmissions?filter[app]={aid}&filter[platform]=IOS&limit=3')['data']:
        print('SON', x['attributes'].get('state'))
    print('BITTI')


LOCS = [('tr', 'tr', 'magaza/ekran-*.png'), ('en-US', 'en', 'magaza/en/ekran-*.png')]


def ekranlar(api, ROOT, lid, desen, sil=True):
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    sets = api('GET', f'/v1/appStoreVersionLocalizations/{lid}/appScreenshotSets')['data']
    st = [s for s in sets if s['attributes']['screenshotDisplayType'] == 'APP_IPHONE_67']
    sid = st[0]['id'] if st else api('POST', '/v1/appScreenshotSets', {'data': {'type': 'appScreenshotSets', 'attributes': {'screenshotDisplayType': 'APP_IPHONE_67'}, 'relationships': {'appStoreVersionLocalization': rel('appStoreVersionLocalizations', lid)}}})['data']['id']
    eski = api('GET', f'/v1/appScreenshotSets/{sid}/appScreenshots')['data']
    if eski and not sil:
        print('OK ekranlar zaten var', len(eski)); return
    for old in eski:
        api('DELETE', f'/v1/appScreenshots/{old["id"]}')
    for f in sorted(glob.glob(os.path.join(ROOT, desen))):
        b = open(f, 'rb').read()
        r = api('POST', '/v1/appScreenshots', {'data': {'type': 'appScreenshots', 'attributes': {'fileName': os.path.basename(f), 'fileSize': len(b)}, 'relationships': {'appScreenshotSet': rel('appScreenshotSets', sid)}}})['data']
        for op in r['attributes']['uploadOperations']:
            h = {x['name']: x['value'] for x in op['requestHeaders']}
            requests.request(op['method'], op['url'], headers=h, data=b[op['offset']:op['offset'] + op['length']]).raise_for_status()
        api('PATCH', f'/v1/appScreenshots/{r["id"]}', {'data': {'type': 'appScreenshots', 'id': r['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(b).hexdigest()}}})
        print('OK ekran', desen.split('/')[1], os.path.basename(f))


def surum(g):
    """Yeni sürümü hazırlar: sürüm kaydı, iki dilde metin ve 'yenilikler', İngilizce ekranlar, inceleme notu, build. Göndermez."""
    api = g['api']; ROOT = g['ROOT']; aid = g['app']()['id']
    V = os.environ.get('SURUM', '').strip() or '1.1'
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    vs = api('GET', f'/v1/apps/{aid}/appStoreVersions')['data']
    ver = [v for v in vs if v['attributes']['versionString'] == V]
    if ver:
        vid = ver[0]['id']; print('OK surum var', V, ver[0]['attributes']['appStoreState'])
    else:
        vid = api('POST', '/v1/appStoreVersions', {'data': {'type': 'appStoreVersions', 'attributes': {'platform': 'IOS', 'versionString': V}, 'relationships': {'app': rel('apps', aid)}}})['data']['id']; print('OK surum acildi', V)
    M = {f: json.load(open(os.path.join(ROOT, 'magaza', f + '.json'))) for _, f, _ in LOCS}
    M['tr'].setdefault('name', 'Mucid')
    api('PATCH', f'/v1/appStoreVersions/{vid}', {'data': {'type': 'appStoreVersions', 'id': vid, 'attributes': {'copyright': M['tr']['copyright']}}})
    # uygulama bilgisi (ad, alt başlık, gizlilik) her dilde
    info = [i for i in api('GET', f'/v1/apps/{aid}/appInfos')['data'] if i['attributes']['state'] != 'READY_FOR_DISTRIBUTION'][0]; iid = info['id']
    have = {l['attributes']['locale']: l['id'] for l in api('GET', f'/v1/appInfos/{iid}/appInfoLocalizations')['data']}
    for loc, f, _ in LOCS:
        at = {'subtitle': M[f]['subtitle'], 'privacyPolicyUrl': M[f]['privacyPolicyUrl']}
        if loc in have:
            api('PATCH', f'/v1/appInfoLocalizations/{have[loc]}', {'data': {'type': 'appInfoLocalizations', 'id': have[loc], 'attributes': at}})
        else:
            adlar = M[f]['name'] if isinstance(M[f]['name'], list) else [M[f]['name']]
            for ad in adlar:  # ad başka hesapta kullanılıyorsa sıradakini dene
                if api('POST', '/v1/appInfoLocalizations', {'data': {'type': 'appInfoLocalizations', 'attributes': dict(at, locale=loc, name=ad), 'relationships': {'appInfo': rel('appInfos', iid)}}}, soft=True) is not None:
                    print('OK ad', loc, ad); break
            else:
                print('!! hicbir ad olmadi', loc); sys.exit(1)
        print('OK bilgi', loc)
    # sürüm metinleri
    have = {l['attributes']['locale']: l['id'] for l in api('GET', f'/v1/appStoreVersions/{vid}/appStoreVersionLocalizations')['data']}
    for loc, f, desen in LOCS:
        at = {k: M[f][k] for k in ('description', 'keywords', 'promotionalText', 'supportUrl', 'marketingUrl', 'whatsNew')}
        if loc in have:
            lid = have[loc]; api('PATCH', f'/v1/appStoreVersionLocalizations/{lid}', {'data': {'type': 'appStoreVersionLocalizations', 'id': lid, 'attributes': at}})
        else:
            lid = api('POST', '/v1/appStoreVersionLocalizations', {'data': {'type': 'appStoreVersionLocalizations', 'attributes': dict(at, locale=loc), 'relationships': {'appStoreVersion': rel('appStoreVersions', vid)}}})['data']['id']
        print('OK metinler', loc)
        ekranlar(api, ROOT, lid, desen, sil=(loc != 'tr'))
    # inceleme notu
    t = open(os.path.join(ROOT, 'magaza', 'inceleme.txt')).read().replace('{VIDEO}', os.environ.get('VIDEO', '').strip() or 'https://youtube.com/shorts/7R9FnMBBOtQ').strip()
    rd = api('GET', f'/v1/appStoreVersions/{vid}/appStoreReviewDetail', soft=True)
    if rd and rd.get('data'):
        api('PATCH', f'/v1/appStoreReviewDetails/{rd["data"]["id"]}', {'data': {'type': 'appStoreReviewDetails', 'id': rd['data']['id'], 'attributes': {'notes': t[:4000], 'demoAccountRequired': False}}})
        a = rd['data']['attributes']; print('OK inceleme notu · iletisim', 'var' if a.get('contactEmail') and a.get('contactPhone') else 'EKSIK')
    else:
        old = [v for v in vs if v['attributes']['versionString'] != V]
        c = {}
        if old:
            o = api('GET', f'/v1/appStoreVersions/{old[0]["id"]}/appStoreReviewDetail', soft=True)
            if o and o.get('data'):
                c = {k: o['data']['attributes'].get(k) for k in ('contactFirstName', 'contactLastName', 'contactPhone', 'contactEmail')}
        api('POST', '/v1/appStoreReviewDetails', {'data': {'type': 'appStoreReviewDetails', 'attributes': dict({k: x for k, x in c.items() if x}, notes=t[:4000], demoAccountRequired=False), 'relationships': {'appStoreVersion': rel('appStoreVersions', vid)}}})
        print('OK inceleme notu · iletisim', 'kopyalandi' if c.get('contactEmail') else 'EKSIK')
    # build
    bs = api('GET', f'/v1/builds?filter[app]={aid}&filter[preReleaseVersion.version]={V}&filter[processingState]=VALID&sort=-uploadedDate&limit=1')['data']
    if bs:
        api('PATCH', f'/v1/appStoreVersions/{vid}/relationships/build', {'data': {'type': 'builds', 'id': bs[0]['id']}}); print('OK build', bs[0]['attributes']['version'])
    else:
        print('?? bu surum icin hazir build yok')
    print('BITTI')


def gonder(g):
    """Hazırlanan sürümü incelemeye gönderir."""
    api = g['api']; aid = g['app']()['id']
    V = os.environ.get('SURUM', '').strip() or '1.1'
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    vid = [v for v in api('GET', f'/v1/apps/{aid}/appStoreVersions')['data'] if v['attributes']['versionString'] == V][0]['id']
    if not api('GET', f'/v1/appStoreVersions/{vid}/build', soft=True).get('data'):
        print('!! build bagli degil'); sys.exit(1)
    subs = [s for s in api('GET', f'/v1/reviewSubmissions?filter[app]={aid}&filter[platform]=IOS&limit=10')['data'] if s['attributes'].get('state') == 'READY_FOR_REVIEW']
    sid = subs[0]['id'] if subs else api('POST', '/v1/reviewSubmissions', {'data': {'type': 'reviewSubmissions', 'attributes': {'platform': 'IOS'}, 'relationships': {'app': rel('apps', aid)}}})['data']['id']
    api('POST', '/v1/reviewSubmissionItems', {'data': {'type': 'reviewSubmissionItems', 'relationships': {'reviewSubmission': rel('reviewSubmissions', sid), 'appStoreVersion': rel('appStoreVersions', vid)}}}, soft=True)
    r = api('PATCH', f'/v1/reviewSubmissions/{sid}', {'data': {'type': 'reviewSubmissions', 'id': sid, 'attributes': {'submitted': True}}}, soft=True)
    print('OK incelemeye gonderildi' if r is not None else '?? gonderilemedi')
    print('BITTI')
