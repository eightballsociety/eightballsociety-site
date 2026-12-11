"""Génère le site Eightball Society à partir des contenus modifiables (dossier content/).

Lancé automatiquement par Netlify à chaque publication depuis /admin.
En local : python3 build.py  → le site est écrit dans dist/
"""
import base64, hashlib, html, json, os, re, shutil
from urllib.parse import quote
from PIL import Image, ImageOps
try:  # photos iPhone (.heic)
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'static')
OUT = os.path.join(ROOT, 'dist')
CONTENT = os.path.join(ROOT, 'content')

def load(name):
    with open(os.path.join(CONTENT, name), encoding='utf-8') as f:
        return json.load(f)

SITE = load('site.json')
TEL = SITE['telephone'].strip()
TEL_DIGITS = re.sub(r'\D', '', TEL)
TEL_INTL = '+33' + TEL_DIGITS[1:] if TEL_DIGITS.startswith('0') else '+' + TEL_DIGITS
TEL_H = 'tel:' + TEL_INTL
MAIL = SITE['email'].strip()
INSTA = SITE['instagram'].strip()
RUE, CP, VILLE = SITE['adresse_rue'].strip(), SITE['adresse_cp'].strip(), SITE['adresse_ville'].strip()
ADDR = f'{RUE}, {CP} {VILLE}'
MAPS = 'https://www.google.com/maps/search/?api=1&amp;query=' + '+'.join(f'{RUE} {CP} {VILLE}'.split())

NAV = [('index.html', 'Accueil'), ('studios.html', 'Studio'), ('repetition.html', 'Répétition'), ('school.html', 'School'), ('salle.html', 'La salle')]

# ------------------------------------------------------------------ texte
def esc(s):
    return html.escape(s or '', quote=False)

def attr(s):
    return html.escape(s or '', quote=True)

LINK = re.compile(r'\[([^\]]+)\]\(([^)\s]+)\)')

def inline(s):
    """Texte simple → HTML : échappe, convertit [texte](lien) et les retours à la ligne."""
    s = esc((s or '').strip())
    s = LINK.sub(lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', s)
    return s.replace('\n', '<br>')

def prose(s):
    """Mini-markdown pour les pages légales : ## titre, paragraphes, liens."""
    out = []
    for block in re.split(r'\n\s*\n', (s or '').strip()):
        lines = [l.rstrip() for l in block.split('\n') if l.strip()]
        para = []
        for l in lines:
            if l.startswith('## '):
                if para:
                    out.append('<p>' + '<br>\n'.join(inline(p) for p in para) + '</p>'); para = []
                out.append('<h2>' + inline(l[3:]) + '</h2>')
            else:
                para.append(l)
        if para:
            out.append('<p>' + '<br>\n'.join(inline(p) for p in para) + '</p>')
    return '\n'.join(out)

# ------------------------------------------------------------------ photos
IMG_SRC = os.path.join(ROOT, 'images-site')  # versions optimisées des photos d'origine
PRECOMP = json.load(open(os.path.join(IMG_SRC, 'precomputed.json')))
GEN_DIR = 'assets/img/u'
_cache = {}

def _variants(src, widths):
    """Retourne [(chemin public, largeur, hauteur)] triés par largeur."""
    key = (src, tuple(widths))
    if key in _cache:
        return _cache[key]
    rel = src.lstrip('/')
    path = os.path.join(SRC, rel)
    if not os.path.isfile(path):
        raise SystemExit(f'Photo introuvable : {src}')
    stem = os.path.splitext(os.path.basename(rel))[0]
    digest = hashlib.sha1(open(path, 'rb').read()).hexdigest()
    res = []
    if PRECOMP.get(stem) == digest:
        # photo d'origine du site : on réutilise les versions déjà optimisées
        d = IMG_SRC
        for f in os.listdir(d):
            if f == stem + '.webp' or re.fullmatch(re.escape(stem) + r'-\d+\.webp', f):
                with Image.open(os.path.join(d, f)) as im:
                    res.append(('assets/img/' + f, im.width, im.height))
    else:
        safe = re.sub(r'[^a-z0-9]+', '-', stem.lower()).strip('-') or 'photo'
        os.makedirs(os.path.join(OUT, GEN_DIR), exist_ok=True)
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode not in ('RGB', 'RGBA'):
                im = im.convert('RGB')
            ws = sorted({min(w, im.width) for w in widths})
            for w in ws:
                h = round(im.height * w / im.width)
                name = f'{GEN_DIR}/{safe}-{digest[:8]}-{w}.webp'
                out = os.path.join(OUT, name)
                if not os.path.exists(out):
                    im.resize((w, h), Image.LANCZOS).save(out, 'WEBP', quality=86 if w >= 2000 else 84, method=6)
                res.append((name, w, h))
    res.sort(key=lambda r: r[1])
    _cache[key] = res
    return res

# Téléphone : les iPhone ont un écran « × 3 ». Sans limite, ils téléchargent la version 1400 px d'une photo
# affichée sur ~330 px. En annonçant une taille aux 2/3 de la vraie, ils prennent la version 800 px
# (encore plus de 2 pixels par point : aussi nette à l'œil, 2 à 3 fois plus légère).
PHOTO = '(max-width:760px) 67vw, 50vw'

def img(photo, sizes=PHOTO, eager=False, alt=None, high=True):
    if not photo or not photo.get('src'):
        return ''
    v = _variants(photo['src'], (800, 1400, 2400))
    # eager : visible dès l'arrivée (pas de lazy) ; high : photo principale, à charger en premier
    load = ('fetchpriority="high"' if high else '') if eager else 'loading="lazy"'
    a = photo.get('alt', '') if alt is None else alt
    srcset = ', '.join(f'{p} {w}w' for p, w, h in v)
    big = v[-1]
    return (f'<img src="{v[0][0]}" srcset="{srcset}" '
            f'sizes="{sizes}" width="{big[1]}" height="{big[2]}" alt="{attr(a)}" {load + " " if load else ""}decoding="async">')

def door(desktop, alt):
    # Une seule photo (la large) : la photo « mobile » en est exactement la moitié droite.
    # Le CSS la zoome et la fait glisser en continu selon la taille de la fenêtre : plus de saut.
    d = _variants(desktop, (1400, 2400))
    ds = ', '.join(f'{p} {w}w' for p, w, h in d)
    return (f' <div class="door-box"><img class="door" src="{d[-1][0]}" srcset="{ds}" '
            f'sizes="(max-width:760px) 200vw, 100vw" width="{d[-1][1]}" height="{d[-1][2]}" '
            f'alt="{attr(alt)}" fetchpriority="high"></div>')

# ------------------------------------------------------------------ gabarit
# Version de la feuille de style : le navigateur recharge le style dès qu'il change
# Le petit fond flou de la porte (1,5 ko) est intégré dans le CSS publié : il s'affiche tout de suite
# au lieu d'être découvert tard par le navigateur (plus rapide sur téléphone).
FOND = 'img/porte-fond.webp'
FOND_DATA = open(os.path.join(IMG_SRC, os.path.basename(FOND)), 'rb').read()
CSS_V = hashlib.sha1(open(os.path.join(SRC, 'assets/style.css'), 'rb').read() + FOND_DATA).hexdigest()[:8]

def header(active):
    links = ''.join(f'<a href="{h}"{" aria-current=page" if h == active else ""}>{t}</a>' for h, t in NAV)
    cur = ' aria-current="page"' if active == 'contact.html' else ''
    return f'''<a class="skip" href="#main">Aller au contenu</a>
<header class="site-header"><div class="header-inner wrap">
<a class="brand" href="index.html" aria-label="Eightball Society — accueil"><span>[</span> EIGHTBALL SOCIETY <span>]</span></a>
<button class="menu-toggle" type="button" aria-expanded="false" aria-controls="nav">Menu</button>
<nav id="nav" class="nav" aria-label="Navigation principale">{links}<a class="nav-cta" href="contact.html"{cur}>Contact</a></nav>
</div></header>'''

FOOTER = f'''<footer class="site-footer wrap">
<div class="footer-top"><a class="brand" href="index.html" aria-label="Eightball Society — accueil"><span>[</span> EIGHTBALL SOCIETY <span>]</span></a>
<div class="footer-links"><a href="studios.html">Studio</a><a href="repetition.html">Répétition</a><a href="school.html">School</a><a href="salle.html">La salle</a><a href="contact.html">Contact</a><a href="{INSTA}">Instagram</a></div></div>
<div class="footer-bottom"><span>{esc(ADDR)}<br><a href="{TEL_H}">{esc(TEL)}</a> · <a href="mailto:{MAIL}">{esc(MAIL)}</a></span>
<div class="footer-links"><a href="mentions-legales.html">Mentions légales</a><a href="confidentialite.html">Confidentialité</a></div></div>
</footer>'''

def CTA(subject):
    from urllib.parse import quote
    return f'''<section class="cta"><div><h2>{inline(SITE['cta_titre'])}</h2><p>{inline(SITE['cta_texte'])}</p></div>
<div class="actions"><a class="button ink" href="{TEL_H}">Appeler le {esc(TEL)}</a><a class="linkline" href="mailto:{MAIL}?subject={quote(subject or 'Eightball')}">{inline(SITE['cta_bouton_mail'])}</a></div></section>'''

SCRIPT = '''<script>{const r=document.documentElement;r.classList.add('js');const h=document.querySelector('.site-header');const f=()=>r.style.setProperty('--hh',h.offsetHeight+'px');f();new ResizeObserver(f).observe(h);
const t=document.querySelector('.menu-toggle'),n=document.getElementById('nav');
const bg=[document.getElementById('main'),document.querySelector('.site-footer'),document.querySelector('.skip')];
const set=o=>{t.setAttribute('aria-expanded',o);t.textContent=o?'Fermer':'Menu';n.classList.toggle('open',o);r.classList.toggle('menu-open',o);bg.forEach(e=>{if(e)e.inert=o});if(o)n.querySelector('a')?.focus({preventScroll:true})};
t.addEventListener('click',()=>set(t.getAttribute('aria-expanded')!=='true'));
n.addEventListener('click',e=>{if(e.target.closest('a'))set(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&n.classList.contains('open')){set(false);t.focus()}});
addEventListener('resize',()=>{if(innerWidth>760)set(false)});
const ho=document.querySelector('.home-opening');if(ho){r.classList.add('home');const hh=ho.querySelector('.home-hero');const s=()=>r.classList.toggle('solid',scrollY>hh.offsetHeight-h.offsetHeight-8);s();addEventListener('scroll',s,{passive:true});addEventListener('resize',s)}
if(r.classList.contains('rv')){const io=new IntersectionObserver(es=>{let k=0;es.forEach(e=>{if(!e.isIntersecting)return;e.target.style.transitionDelay=(k++*90)+'ms';e.target.classList.add('in');io.unobserve(e.target)})},{rootMargin:'0px 0px -8% 0px'});document.querySelectorAll('.feature>.f-media,.feature>.f-text,.practical>div,.cta>*,.contact-grid>div').forEach(e=>io.observe(e))}
const j=document.querySelector('.jump');if(j&&'IntersectionObserver' in window){const L=[...j.querySelectorAll('a')];const io=new IntersectionObserver(es=>{es.forEach(e=>{if(!e.isIntersecting)return;L.forEach(a=>{const on=a.getAttribute('href')==='#'+e.target.id;a.classList.toggle('on',on);if(on&&getComputedStyle(j).position==='sticky')j.scrollTo({left:a.offsetLeft-j.offsetLeft-16,behavior:'smooth'})})})},{rootMargin:'-45% 0px -50% 0px'});L.forEach(a=>{const t=document.querySelector(a.getAttribute('href'));t&&io.observe(t)})}}</script>'''

# Posé dans le <head> : « js » tout de suite (pas de clignotement), « rv » = apparitions douces au défilement
# (seulement si le navigateur sait le faire et si « réduire les animations » n'est pas activé).
HEAD_JS = "<script>{const c=document.documentElement.classList;c.add('js');if('IntersectionObserver' in window&&!matchMedia('(prefers-reduced-motion: reduce)').matches)c.add('rv')}</script>"

# Statistiques de fréquentation (Umami : sans cookie, anonyme ; data-domains = ne compte que le vrai site)
STATS = '<script defer src="https://cloud.umami.is/script.js" data-website-id="f4aaffee-75a5-4590-b569-6e462c0f8966" data-domains="eightballsociety.fr"></script>'

# Renvoie vers /admin les liens d'invitation et de mot de passe envoyés par email
IDENTITY = '''<script>if(/(invite|recovery|confirmation|email_change)_token=/.test(location.hash))location.replace('/admin/'+location.hash)</script>'''

def page(fname, title, desc, active, body, extra_head='', og=None):
    url = 'https://eightballsociety.fr/' + ('' if fname == 'index.html' else fname)
    canon = '' if fname == '404.html' else f'<link rel="canonical" href="{url}"><meta property="og:url" content="{url}"><meta property="og:image" content="https://eightballsociety.fr/{og or OG_IMAGE}">'
    title, desc = attr(title), attr(desc)
    doc = f'''<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="format-detection" content="telephone=no">
<title>{title}</title><meta name="description" content="{desc}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:type" content="website"><meta property="og:locale" content="fr_FR"><meta property="og:site_name" content="Eightball Society"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#d9d7cf"><link rel="icon" href="favicon.ico" sizes="48x48"><link rel="icon" type="image/png" sizes="32x32" href="assets/favicon-32.png"><link rel="icon" type="image/png" sizes="16x16" href="assets/favicon-16.png"><link rel="apple-touch-icon" href="assets/apple-touch-icon.png"><link rel="manifest" href="site.webmanifest">{canon}
<link rel="preload" href="assets/fonts/DMSans-var.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="assets/fonts/BarlowCondensed-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/style.css?v={CSS_V}">{HEAD_JS}{extra_head}
</head><body>
{header(active)}
<main id="main" tabindex="-1">
{body}
</main>
{FOOTER}
{SCRIPT}
{STATS}
</body></html>
'''
    head, sep, rest = doc.partition('<body>')
    rest = re.sub(r'(\d) (?=h\b|h–|€|500|personnes|morceaux)', r'\1&nbsp;', rest)
    with open(os.path.join(OUT, fname), 'w', encoding='utf-8') as f:
        f.write(head + sep + rest)

def rates(rows):
    if not rows:
        return ''
    out = '<div class="rates">'
    for r in rows:
        sub = (r.get('detail') or '').strip()
        unit = (r.get('unite') or '').strip()
        out += (f'<div class="rate-row"><div><h3 class="rate-name">{inline(r.get("nom"))}</h3>{f"<p>{inline(sub)}</p>" if sub else ""}</div>'
                f'<p class="rate">{inline(r.get("prix"))}{f"<small>{inline(unit)}</small>" if unit else ""}</p></div>')
    return out + '</div>'

def gear(s):
    items = [i for i in (s.get('liste') or []) if str(i).strip()]
    if not items:
        return ''
    h3 = f'<h3>{inline(s["liste_titre"])}</h3>\n  ' if (s.get('liste_titre') or '').strip() else ''
    cls = 'gear one' if s.get('liste_une_colonne') else 'gear'
    return h3 + f'<ul class="{cls}">\n' + ''.join(f'   <li>{inline(i)}</li>\n' for i in items) + '  </ul>'

DUO = '(max-width:760px) 56vw, 25vw'

def feature(s, i):
    cls = 'feature reverse wrap' if i % 2 else 'feature wrap'
    sid = f' id="{attr(s["ancre"].strip())}"' if (s.get('ancre') or '').strip() else ''
    duo = [p for p in (s.get('photo2'), s.get('photo3')) if p and p.get('src')]
    media = img(s.get('photo'))
    if duo:
        media += '\n  <div class="duo">' + ''.join(img(p, DUO) for p in duo) + '</div>'
    parts = []
    if (s.get('surtitre') or '').strip():
        parts.append(f'<span class="eyebrow">{inline(s["surtitre"])}</span><h2>{inline(s.get("titre"))}</h2>')
    else:
        parts.append(f'<h2>{inline(s.get("titre"))}</h2>')
    if (s.get('intro') or '').strip():
        parts.append(f'<p class="intro">{inline(s["intro"])}</p>')
    g = gear(s)
    if s.get('liste_avant_tarifs') and g:
        parts.append(g)
    if s.get('tarifs'):
        parts.append(rates(s['tarifs']))
    if not s.get('liste_avant_tarifs') and g:
        parts.append(g)
    if (s.get('encadre') or '').strip():
        parts.append(f'<p class="callout">{inline(s["encadre"])}</p>')
    if (s.get('note') or '').strip():
        parts.append(f'<p class="note">{inline(s["note"])}</p>')
    links = []
    sujet = (s.get('surtitre') or s.get('titre') or '').strip().rstrip('.')
    if s.get('tarifs') and (SITE.get('mail_tarifs') or '').strip() and sujet:
        corps = f'Bonjour,\n\nJe vous contacte à propos de : {sujet}.\n\n'
        links.append(f'<a class="linkline" href="mailto:{MAIL}?subject={quote("Eightball — " + sujet)}&amp;body={quote(corps)}">{inline(SITE["mail_tarifs"])}</a>')
    if (s.get('lien_texte') or '').strip() and (s.get('lien_url') or '').strip():
        links.append(f'<a class="linkline" href="{attr(s["lien_url"].strip())}">{inline(s["lien_texte"])}</a>')
    if links:
        parts.append('<div class="actions">' + ''.join(links) + '</div>')
    return (f'<section class="{cls}"{sid}>\n <div class="f-media">{media}</div>\n'
            f' <div class="f-text">' + '\n  '.join(parts) + '\n </div>\n</section>')

def hero(h, first_anchor):
    dark = h.get('style') != 'tinted'
    t = inline(h.get('titre'))
    if (h.get('titre_orange') or '').strip():
        t += f'<br><span class="accent">{inline(h["titre_orange"])}</span>'
    h1 = f'<h1 class="condensed">{t}</h1>' if h.get('condense') else f'<h1>{t}</h1>'
    out = [f'<span class="eyebrow">{inline(h.get("surtitre"))}</span>', h1]
    if (h.get('chapo') or '').strip():
        out.append(f'<p class="lead">{inline(h["chapo"])}</p>')
    if (h.get('texte') or '').strip():
        out.append(f'<p>{inline(h["texte"])}</p>')
    infos = [i for i in (h.get('infos') or []) if str(i).strip()]
    if infos:  # infos clés, affichées une seule fois en haut de page (ex. adhésion, inscriptions)
        out.append('<ul class="hero-infos">' + ''.join(f'<li>{inline(i)}</li>' for i in infos) + '</ul>')
    if h.get('capacite'):
        out.append(f'<p class="capacity">{int(SITE.get("capacite_salle") or 0)}<span>personnes</span></p>')
    if (h.get('bouton') or '').strip() and first_anchor:
        out.append(f'<div class="actions"><a class="{"button" if dark else "button ink"}" href="#{first_anchor}">{inline(h["bouton"])}</a></div>')
    return (f'<section class="page-hero {"dark" if dark else "tinted"}">\n <div class="hero-text">' + '\n '.join(out) + '</div>\n'
            f' <figure>{img(h.get("photo"), eager=True)}</figure>\n</section>')

def og_image(photo):
    """Image de partage (WhatsApp, Facebook…) : la photo du haut de la page, version ~1400 px."""
    if not photo or not photo.get('src'):
        return None
    v = _variants(photo['src'], (800, 1400, 2400))
    return min(v, key=lambda r: abs(r[1] - 1400))[0]

NUM = re.compile(r'\d+(?:[.,]\d+)?')

def offer(t):
    """Une ligne de tarif → offre lisible par Google (prix, fourchette « 100 à 200 € », « Dès 16 € »)."""
    o = {'@type': 'Offer', 'name': (t.get('nom') or '').strip()}
    if (t.get('detail') or '').strip():
        o['description'] = t['detail'].strip()
    prix = t.get('prix') or ''
    nums = [n.replace(',', '.') for n in NUM.findall(prix)]
    unit = (t.get('unite') or '').strip().lstrip('/').strip()
    if nums:
        spec = {'@type': 'UnitPriceSpecification', 'priceCurrency': 'EUR'}
        if len(nums) >= 2:
            spec['minPrice'], spec['maxPrice'] = nums[0], nums[1]
        elif re.match(r'\s*(d[èe]s|[àa] partir de)\b', prix, re.I):
            spec['minPrice'] = nums[0]
        else:
            spec['price'] = nums[0]
        if unit:
            spec['unitText'] = unit
        o['priceSpecification'] = spec
    return o

def service_ld(data):
    """Données structurées d'une page (Studios, Répétition, School, La salle) : ses prestations et
    leurs prix, tirés des tarifs modifiables dans /admin."""
    offers = [offer(t) for s in (data.get('sections') or []) for t in (s.get('tarifs') or []) if (t.get('nom') or '').strip()]
    if not offers:
        return ''
    name = re.sub(r'\s*\|\s*Eightball Society\s*$', '', data.get('seo_titre') or '')
    d = {'@context': 'https://schema.org', '@type': 'Service', 'name': name, 'description': data.get('seo_description', ''),
         'provider': {'@type': 'MusicVenue', 'name': 'Eightball Society', 'url': 'https://eightballsociety.fr/'},
         'areaServed': ['Villenoy', 'Meaux', 'Seine-et-Marne'],
         'hasOfferCatalog': {'@type': 'OfferCatalog', 'name': name, 'itemListElement': offers}}
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '</script>'

def section_page(fname, data, extra_head=''):
    secs = data.get('sections') or []
    anchors = [s.get('ancre', '').strip() for s in secs if (s.get('ancre') or '').strip()]
    body = '\n' + hero(data['hero'], anchors[0] if anchors else '') + '\n'
    jump = [(s['ancre'].strip(), s['menu'].strip()) for s in secs if (s.get('ancre') or '').strip() and (s.get('menu') or '').strip()]
    if len(jump) > 1:
        body += '<nav class="jump wrap" aria-label="Dans cette page">' + ''.join(f'<a href="#{attr(a)}">{inline(m)}</a>' for a, m in jump) + '</nav>\n'
    body += '\n'.join(feature(s, i) for i, s in enumerate(secs)) + '\n' + CTA(data.get('mail_sujet'))
    page(fname, data['seo_titre'], data['seo_description'], fname, body, extra_head + service_ld(data), og_image(data['hero'].get('photo')))

# Anciens liens studios.html#repetition / #residences → nouvelle page Répétition (même section)
MOVED = '''<script>if(/^#(repetition|residences)$/.test(location.hash))location.replace('repetition.html'+location.hash)</script>'''

# ------------------------------------------------------------------ build
if os.path.exists(OUT):
    shutil.rmtree(OUT)
shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns('.DS_Store'))
shutil.copytree(IMG_SRC, os.path.join(OUT, 'assets/img'), ignore=shutil.ignore_patterns('precomputed.json', '.DS_Store'), dirs_exist_ok=True)
_css = os.path.join(OUT, 'assets/style.css')
_c = open(_css, encoding='utf-8').read()
assert f'url({FOND})' in _c, 'fond de la porte introuvable dans style.css'
open(_css, 'w', encoding='utf-8').write(_c.replace(f'url({FOND})', 'url(data:image/webp;base64,' + base64.b64encode(FOND_DATA).decode() + ')'))

home = load('pages/accueil.json')
OG_IMAGE = _variants(home['porte_ordi'], (1400, 2400))[0][0]

# Horaires pour Google : ouvert tous les jours ; heures lues dans « Horaires des studios » (/admin),
# ex. « De 11 h à 3 h du matin ». Si le texte ne contient pas deux heures, on n'envoie rien.
_h = [int(x) for x in re.findall(r'(\d{1,2})\s*h', SITE.get('horaires', ''))]
HOURS = ({'openingHoursSpecification': [{'@type': 'OpeningHoursSpecification',
          'dayOfWeek': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
          'opens': f'{_h[0]:02d}:00', 'closes': f'{_h[1]:02d}:00'}]} if len(_h) >= 2 and all(0 <= x < 24 for x in _h[:2]) else {})

JSONLD = '<script type="application/ld+json">' + json.dumps({
    '@context': 'https://schema.org', '@type': 'MusicVenue', 'name': 'Eightball Society',
    'description': SITE['google_description'],
    'address': {'@type': 'PostalAddress', 'streetAddress': RUE, 'postalCode': CP, 'addressLocality': VILLE, 'addressCountry': 'FR'},
    'telephone': TEL_INTL, 'email': MAIL, 'url': 'https://eightballsociety.fr/', 'sameAs': [INSTA],
    'image': 'https://eightballsociety.fr/' + OG_IMAGE, 'hasMap': MAPS.replace('&amp;', '&'), 'areaServed': ['Villenoy', 'Meaux', 'Seine-et-Marne'],
    'maximumAttendeeCapacity': int(SITE.get('capacite_salle') or 0), **HOURS}, ensure_ascii=False, separators=(',', ':')) + '</script>' + IDENTITY

CATS = [('studios.html', 'STUDIO.'), ('repetition.html', 'RÉPÉTITION.'), ('school.html', 'SCHOOL.'), ('salle.html', 'LA SALLE.')]
cats = home.get('categories') or []
cat_html = ''
for i, (href, default) in enumerate(CATS):
    c = cats[i] if i < len(cats) else {}
    cat_html += f'\n <a class="cat" href="{href}">{img({"src": c.get("photo")}, "(max-width:760px) 50vw, 25vw", eager=True, alt="", high=False)}<span class="cat-name">{inline(c.get("nom") or default)}</span></a>'
suffix = f'<span class="d-only">{inline(home["surtitre_ordi"])}</span>' if (home.get('surtitre_ordi') or '').strip() else ''

page('index.html', home['seo_titre'], home['seo_description'], 'index.html', f'''
<div class="home-opening">
<section class="home-hero">
{door(home['porte_ordi'], home['porte_alt'])}
 <div class="wrap"><span class="eyebrow">{inline(home['surtitre'])}{suffix}</span>
 <h1>{inline(home['titre'])}</h1></div>
</section>
<nav class="cats" aria-label="Les activités d’Eightball">{cat_html}
</nav>
</div>
<section class="dark"><div class="wrap practical">
 <div><span class="eyebrow">Infos pratiques</span><h2>{inline(home['infos_titre'])}</h2></div>
 <div><span class="eyebrow">{inline(home['infos_horaires_label'])}</span><p class="big">{inline(SITE['horaires'])}</p><p>{inline(SITE['horaires_detail'])}</p></div>
 <div><span class="eyebrow">Réserver</span><p class="big"><a href="{TEL_H}">{esc(TEL)}</a></p><p>{inline(home['infos_reserver_texte'])}</p></div>
 <div><span class="eyebrow">Adresse</span><p class="big">{esc(RUE)}<br>{esc(CP)} {esc(VILLE)}</p><p><a href="{MAPS}">{inline(home['infos_itineraire'])}</a></p></div>
</div></section>
{CTA('Eightball')}''', JSONLD)

for name in ('studios', 'repetition', 'school', 'salle'):
    section_page(name + '.html', load(f'pages/{name}.json'), MOVED if name == 'studios' else '')

c = load('pages/contact.json')
page('contact.html', c['seo_titre'], c['seo_description'], 'contact.html', f'''
<section class="contact-hero wrap"><span class="eyebrow">{inline(c['surtitre'])}</span><h1>{inline(c['titre'])}</h1>
<p>{inline(c['texte'])}</p></section>
<section class="contact-grid wrap">
 <div><span class="eyebrow">Téléphone</span><a class="big-link" href="{TEL_H}">{esc(TEL)}</a><p>{inline(c['tel_texte'])}</p></div>
 <div><span class="eyebrow">Email</span><a class="big-link" href="mailto:{MAIL}">{esc(MAIL)}</a><p>{inline(c['mail_texte'])}</p></div>
 <div><span class="eyebrow">Adresse</span><h2>{esc(RUE)}<br>{esc(CP)} {esc(VILLE)}{inline(c.get('adresse_complement'))}</h2><a class="linkline" href="{MAPS}">Ouvrir l’itinéraire</a></div>
 <div><span class="eyebrow">Instagram</span><a class="big-link" href="{INSTA}">{esc(SITE['instagram_nom'])}</a><p>{inline(c['insta_texte'])}</p></div>
 <div><span class="eyebrow">Horaires des studios</span><h2>{inline(SITE['horaires'])}</h2><p>{inline(SITE['horaires_detail'])}</p></div>
</section>''')

for name in ('mentions-legales', 'confidentialite'):
    d = load(f'pages/{name}.json')
    page(name + '.html', d['seo_titre'], d['seo_description'], '', f'''
<section class="wrap"><div class="prose">
<h1>{inline(d['titre'])}</h1>
{prose(d['texte'])}
</div></section>''')

# ------------------------------------------------------------------ page d'essais (LOCAL SEULEMENT)
# Effets de survol à tester sur ordinateur. Jamais générée sur Netlify (variable NETLIFY), jamais dans
# le sitemap ni le menu : http://localhost:8000/essais.html
if not os.environ.get('NETLIFY'):
    rep = load('pages/repetition.json')
    s0 = rep['sections'][0]
    rows = rates(s0['tarifs'])
    gl = gear(s0)
    ph = img(s0['photo'], '50vw')
    ES_CSS = """<meta name="robots" content="noindex"><style>
.es-intro{padding-block:40px 10px}.es-intro h1{font-size:clamp(2.6rem,5vw,4rem);margin:12px 0 10px}
.es{padding-block:34px;border-top:1px solid var(--line)}.es>.eyebrow{color:var(--orange);margin-bottom:6px}.es>h2{font-size:1.6rem;margin-bottom:6px}.es>p{color:var(--muted);max-width:720px}
.es .demo{margin-top:20px}.es .cats{max-width:1200px;--cat-h:clamp(170px,27svh,320px)}.es .two{display:grid;grid-template-columns:1fr 1fr;gap:6%;align-items:start}
@media(hover:hover) and (pointer:fine){
/* Page en cours : variantes A à E (les crochets du site sont masqués ici, sauf au survol) */
.pv .nav a[aria-current=page]::before,.pv .nav a[aria-current=page]::after{opacity:0!important}
.pa .nav a[aria-current=page]{color:var(--orange)}
.pb .nav a[aria-current=page]::after{content:""!important;opacity:1!important;position:absolute;left:50%!important;top:auto!important;bottom:4px;width:6px;height:6px;background:var(--orange);transform:translateX(-50%)!important;font-size:0}
.pc .nav a:not(.nav-cta){color:var(--muted)}.pc .nav a:not(.nav-cta):hover,.pc .nav a[aria-current=page]{color:var(--ink)}
.pd .nav a[aria-current=page]::after{content:""!important;opacity:1!important;position:absolute;left:0!important;right:0;top:auto!important;bottom:-19px;height:3px;background:var(--orange);transform:none!important;font-size:0}
.pe .nav a[aria-current=page]{background:var(--paper-deep);padding-inline:12px;margin-inline:-12px}
/* 01 : nom qui monte + trait qui se dessine */
.e1 .cat-name{transition:transform .5s cubic-bezier(.22,.8,.24,1)}.e1 .cat-name::after{content:"";display:block;height:3px;margin-top:6px;background:currentColor;transform:scaleX(0);transform-origin:left;transition:transform .5s cubic-bezier(.22,.8,.24,1)}
.e1 .cat:hover .cat-name{transform:translateY(-6px)}.e1 .cat:hover .cat-name::after{transform:scaleX(1)}
/* 02 : les autres catégories s'effacent */
.e2 .cat img{transition:transform .6s,filter .5s}.e2 .cats:hover .cat:not(:hover) img{filter:brightness(.45)}
/* 03 : crochets qui s'écartent (logo) et crochets autour du lien survolé (menu) */
.e3 .brand span{display:inline-block;transition:transform .45s cubic-bezier(.22,.8,.24,1)}.e3 .brand:hover span:first-child{transform:translateX(-6px)}.e3 .brand:hover span:last-child{transform:translateX(6px)}
.e3 .nav a:not(.nav-cta){text-decoration:none!important;position:relative}.e3 .nav a:not(.nav-cta)::before,.e3 .nav a:not(.nav-cta)::after{font-family:'Barlow Condensed',sans-serif;font-weight:700;font-size:1.15em;opacity:0;transition:opacity .25s,transform .35s cubic-bezier(.22,.8,.24,1)}
.e3 .nav a:not(.nav-cta)::before{content:"[";margin-right:4px;transform:translateX(6px)}.e3 .nav a:not(.nav-cta)::after{content:"]";margin-left:4px;transform:translateX(-6px)}
.e3 .nav a:not(.nav-cta):hover::before,.e3 .nav a:not(.nav-cta):hover::after{opacity:1;transform:none}
/* 04 : ligne de tarif qui se met en avant */
.e4 .rate-row{transition:background-color .3s,padding .3s;margin-inline:-14px;padding-inline:14px}.e4 .rate-row:hover{background:var(--paper-deep)}
.e4 .rate-row .rate{transition:transform .35s cubic-bezier(.22,.8,.24,1)}.e4 .rate-row:hover .rate{transform:translateX(-4px)}
/* 05 : soulignement qui se dessine de gauche à droite */
.e5 .linkline{border-bottom:0;background:linear-gradient(currentColor,currentColor) left bottom/100% 1px no-repeat,linear-gradient(var(--orange),var(--orange)) left bottom/0 3px no-repeat;transition:background-size .45s cubic-bezier(.22,.8,.24,1)}
.e5 .linkline:hover{background-size:100% 1px,100% 3px}
/* 06 : flèche qui glisse dans les boutons */
.e6 .button::after{content:"→";display:inline-block;margin-left:10px;transition:transform .35s cubic-bezier(.22,.8,.24,1)}.e6 .button:hover{text-decoration:none}.e6 .button:hover::after{transform:translateX(6px)}
/* 07 : photo qui s'approche dans son cadre */
.e7 .frame{overflow:hidden}.e7 .frame img{transition:transform 1.2s cubic-bezier(.22,.8,.24,1)}.e7 .frame:hover img{transform:scale(1.035)}
/* 08 : puces de la liste qui pivotent */
.e8 .gear li::before{transition:transform .35s cubic-bezier(.22,.8,.24,1)}.e8 .gear li:hover::before{transform:rotate(45deg) scale(1.15)}
}
</style>"""
    def es(n, titre, texte, demo):
        return f'<section class="es wrap e{n}"><span class="eyebrow">Essai {n:02d}</span><h2>{titre}</h2><p>{texte}</p><div class="demo">{demo}</div></section>'
    hdr = ('<div class="header-inner" style="border:1px solid var(--line);padding-inline:24px"><a class="brand" href="#"><span>[</span> EIGHTBALL SOCIETY <span>]</span></a>'
           '<nav class="nav"><a href="#">Accueil</a><a href="#">Studios</a><a href="#">Répétition</a><a href="#">School</a><a href="#">La salle</a><a class="nav-cta" href="#">Contact</a></nav></div>')
    body = ('<section class="wrap es-intro"><span class="eyebrow">Page d’essais · seulement sur ton Mac</span><h1>Effets de survol.</h1>'
            '<p>Passe la souris sur chaque exemple. Note les numéros qui te plaisent et où tu les verrais. Sur téléphone, rien ne change.</p></section>'
            + '<section class="wrap es-intro" style="padding-top:10px"><span class="eyebrow">Page en cours dans le menu</span><h2 style="font-size:1.6rem">Ici, on est sur « Répétition ».</h2><p>Passe aussi la souris sur les autres liens : les crochets du survol restent.</p></section>'
            + ''.join(es(n, t, d, hdr.replace('<nav class="nav">', f'<nav class="nav {k}">').replace('<a href="#">Répétition</a>', '<a href="#" aria-current="page">Répétition</a>').replace('class="header-inner"', f'class="header-inner pv {k}"'))
                      for n, (k, t, d) in enumerate([('pa', 'A · Texte orange', 'Comme dans le menu sur iPhone : la même logique partout.'),
                                                       ('pb', 'B · Petit carré orange dessous', 'Le même carré que les puces des listes « Sur place ».'),
                                                       ('pc', 'C · Les autres liens en gris', 'La page en cours reste noire, les autres s’effacent un peu. Aucune couleur ajoutée.'),
                                                       ('pd', 'D · Trait orange collé au bas de l’en-tête', 'Comme un onglet : un trait épais posé sur la ligne du bas de l’en-tête.'),
                                                       ('pe', 'E · Fond légèrement plus foncé', 'Une petite pastille du gris des tarifs survolés.')], start=11))
            + es(1, 'Catégories : le nom monte, un trait se dessine', 'Accueil. En plus du léger zoom actuel.', f'<nav class="cats">{cat_html}</nav>')
            + es(2, 'Catégories : les autres s’effacent', 'Accueil. Celle qu’on survole reste en pleine lumière.', f'<nav class="cats">{cat_html}</nav>')
            + es(3, 'Crochets [ ] : logo et menu', 'Le motif de la porte : les crochets du logo s’écartent, des crochets encadrent le lien du menu survolé.', hdr)
            + es(4, 'Tarifs : la ligne se met en avant', 'Studios, Répétition, School, La salle.', f'<div style="max-width:620px">{rows}</div>')
            + es(5, 'Liens soulignés : un trait orange se dessine', 'Tous les liens soulignés du site (itinéraire, email…). L’orange reste un fin trait.', f'<div class="actions" style="margin:0"><a class="linkline" href="#">Réserver ou se renseigner par email</a><a class="linkline" href="#">Ouvrir l’itinéraire</a></div>')
            + es(6, 'Boutons : une flèche glisse', 'Boutons « Voir les studios & tarifs », « Appeler »…', '<div class="actions" style="margin:0"><a class="button" href="#">Voir les salles &amp; tarifs</a><a class="button ink" href="#">Appeler le 09 66 02 06 55</a></div>')
            + es(7, 'Photos des sections : elles s’approchent doucement', 'Studios, Répétition, School, La salle. Photo intacte, seulement un très léger zoom.', f'<div class="two"><div class="frame">{ph}</div><div></div></div>')
            + es(8, 'Liste « Sur place » : les puces pivotent', 'Petit détail sur les listes de matériel.', f'<div style="max-width:620px">{gl}</div>'))
    page('essais.html', 'Essais — effets de survol', 'Page d’essais locale.', '', body, ES_CSS)

page('404.html', 'Page introuvable — Eightball Society', 'Cette page n’existe pas.', '', '''
<section class="wrap"><div class="prose"><span class="eyebrow">Erreur 404</span><h1>Cette page<br>n’est pas à l’affiche.</h1>
<p>Le lien a peut-être changé. Retrouvez les studios, les cours et la salle depuis l’accueil.</p>
<a class="button ink" href="/index.html">Revenir à l’accueil</a></div></section>''')

open(os.path.join(OUT, 'robots.txt'), 'w').write('User-agent: *\nAllow: /\nSitemap: https://eightballsociety.fr/sitemap.xml\n')
pages_list = ['', 'studios.html', 'repetition.html', 'school.html', 'salle.html', 'contact.html', 'mentions-legales.html', 'confidentialite.html']
open(os.path.join(OUT, 'sitemap.xml'), 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'  <url><loc>https://eightballsociety.fr/{u}</loc></url>\n' for u in pages_list) + '</urlset>\n')
open(os.path.join(OUT, '_redirects'), 'w').write('# Tout le trafic vers l’adresse officielle\nhttps://eightballsociety-fr.netlify.app/*  https://eightballsociety.fr/:splat  301!\nhttp://eightballsociety-fr.netlify.app/*   https://eightballsociety.fr/:splat  301!\n')
# Données pour l'aperçu de /admin (static/admin/preview.js) : coordonnées, page Contact, version du style
json.dump({'site': SITE, 'contact': load('pages/contact.json'), 'css_v': CSS_V},
          open(os.path.join(OUT, 'admin', 'preview-data.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print('Site généré dans dist/')
