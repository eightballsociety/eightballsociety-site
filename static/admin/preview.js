/* Aperçu fidèle dans /admin (Decap CMS).
   À droite des champs : la vraie page, avec la vraie feuille de style du site, en version
   « Ordinateur » ou « Téléphone », mise à jour à chaque frappe.
   Le HTML reproduit celui de build.py : si on change la structure d'une page dans build.py,
   il faut faire le même changement ici (fonctions du même nom). */
(function () {
  'use strict';
  if (!window.CMS) return;

  // ------------------------------------------------------------ données communes (écrites par build.py)
  var DATA = { site: {}, css_v: '' };
  var ready = fetch('/admin/preview-data.json', { cache: 'no-store' })
    .then(function (r) { return r.json(); })
    .then(function (d) { DATA = d; })
    .catch(function () {});

  // ------------------------------------------------------------ texte (comme build.py)
  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function attr(s) { return esc(s).replace(/"/g, '&quot;').replace(/'/g, '&#x27;'); }
  function tr(s) { return String(s == null ? '' : s).trim(); }
  function inline(s) {
    return esc(tr(s)).replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, '<a href="$2">$1</a>').replace(/\n/g, '<br>');
  }
  function prose(s) {
    var out = [];
    tr(s).split(/\n\s*\n/).forEach(function (block) {
      var para = [];
      block.split('\n').filter(function (l) { return l.trim(); }).forEach(function (l) {
        l = l.replace(/\s+$/, '');
        if (l.indexOf('## ') === 0) {
          if (para.length) { out.push('<p>' + para.map(inline).join('<br>\n') + '</p>'); para = []; }
          out.push('<h2>' + inline(l.slice(3)) + '</h2>');
        } else para.push(l);
      });
      if (para.length) out.push('<p>' + para.map(inline).join('<br>\n') + '</p>');
    });
    return out.join('\n');
  }
  function nbsp(html) { return html.replace(/(\d) (?=h\b|h–|€|500|personnes|morceaux)/g, '$1&nbsp;'); }
  function q(s) { return encodeURIComponent(s); }

  function S() { return DATA.site || {}; }
  function tel() { return tr(S().telephone); }
  function telH() {
    var d = tel().replace(/\D/g, '');
    return 'tel:' + (d.charAt(0) === '0' ? '+33' + d.slice(1) : '+' + d);
  }
  function mail() { return tr(S().email); }
  function rue() { return tr(S().adresse_rue); }
  function cp() { return tr(S().adresse_cp); }
  function ville() { return tr(S().adresse_ville); }
  function maps() { return 'https://www.google.com/maps/search/?api=1&amp;query=' + (rue() + ' ' + cp() + ' ' + ville()).split(/\s+/).join('+'); }

  // ------------------------------------------------------------ morceaux de page (comme build.py)
  var NAV = [['index.html', 'Accueil'], ['studios.html', 'Studio'], ['repetition.html', 'Répétition'], ['school.html', 'School'], ['salle.html', 'La salle']];

  function header(active) {
    var links = NAV.map(function (n) { return '<a href="#"' + (n[0] === active ? ' aria-current=page' : '') + '>' + n[1] + '</a>'; }).join('');
    return '<header class="site-header"><div class="header-inner wrap">' +
      '<a class="brand" href="#"><span>[</span> EIGHTBALL SOCIETY <span>]</span></a>' +
      '<button class="menu-toggle" type="button">Menu</button>' +
      '<nav id="nav" class="nav">' + links + '<a class="nav-cta" href="#"' + (active === 'contact.html' ? ' aria-current="page"' : '') + '>Contact</a></nav>' +
      '</div></header>';
  }
  function footer() {
    return '<footer class="site-footer wrap"><div class="footer-top"><a class="brand" href="#"><span>[</span> EIGHTBALL SOCIETY <span>]</span></a>' +
      '<div class="footer-links"><a href="#">Studio</a><a href="#">Répétition</a><a href="#">School</a><a href="#">La salle</a><a href="#">Contact</a><a href="#">Instagram</a></div></div>' +
      '<div class="footer-bottom"><span>' + esc(rue() + ', ' + cp() + ' ' + ville()) + '<br><a href="#">' + esc(tel()) + '</a> · <a href="#">' + esc(mail()) + '</a></span>' +
      '<div class="footer-links"><a href="#">Mentions légales</a><a href="#">Confidentialité</a></div></div></footer>';
  }
  function cta(subject) {
    var s = S();
    return '<section class="cta"><div><h2>' + inline(s.cta_titre) + '</h2><p>' + inline(s.cta_texte) + '</p></div>' +
      '<div class="actions"><a class="button ink" href="#">Appeler le ' + esc(tel()) + '</a><a class="linkline" href="#">' + inline(s.cta_bouton_mail) + '</a></div></section>';
  }

  function img(photo, A, eager) {
    if (!photo || !photo.src) return '';
    return '<img src="' + attr(A(photo.src)) + '" alt="' + attr(photo.alt) + '"' + (eager ? '' : ' loading="lazy"') + '>';
  }
  function rates(rows) {
    if (!rows || !rows.length) return '';
    return '<div class="rates">' + rows.map(function (r) {
      var sub = tr(r.detail), unit = tr(r.unite);
      return '<div class="rate-row"><div><h3 class="rate-name">' + inline(r.nom) + '</h3>' + (sub ? '<p>' + inline(sub) + '</p>' : '') + '</div>' +
        '<p class="rate">' + inline(r.prix) + (unit ? '<small>' + inline(unit) + '</small>' : '') + '</p></div>';
    }).join('') + '</div>';
  }
  function gear(s) {
    var items = (s.liste || []).filter(function (i) { return tr(i); });
    if (!items.length) return '';
    var h3 = tr(s.liste_titre) ? '<h3>' + inline(s.liste_titre) + '</h3>' : '';
    return h3 + '<ul class="' + (s.liste_une_colonne ? 'gear one' : 'gear') + '">' + items.map(function (i) { return '<li>' + inline(i) + '</li>'; }).join('') + '</ul>';
  }
  function feature(s, i, A) {
    var cls = i % 2 ? 'feature reverse wrap' : 'feature wrap';
    var sid = tr(s.ancre) ? ' id="' + attr(tr(s.ancre)) + '"' : '';
    var duo = [s.photo2, s.photo3].filter(function (p) { return p && p.src; });
    var media = img(s.photo, A);
    if (duo.length) media += '<div class="duo">' + duo.map(function (p) { return img(p, A); }).join('') + '</div>';
    var parts = [];
    parts.push((tr(s.surtitre) ? '<span class="eyebrow">' + inline(s.surtitre) + '</span>' : '') + '<h2>' + inline(s.titre) + '</h2>');
    if (tr(s.intro)) parts.push('<p class="intro">' + inline(s.intro) + '</p>');
    var g = gear(s);
    if (s.liste_avant_tarifs && g) parts.push(g);
    if (s.tarifs && s.tarifs.length) parts.push(rates(s.tarifs));
    if (!s.liste_avant_tarifs && g) parts.push(g);
    if (tr(s.encadre)) parts.push('<p class="callout">' + inline(s.encadre) + '</p>');
    if (tr(s.note)) parts.push('<p class="note">' + inline(s.note) + '</p>');
    var links = [];
    if (s.tarifs && s.tarifs.length && tr(S().mail_tarifs) && tr(s.surtitre || s.titre)) links.push('<a class="linkline" href="#">' + inline(S().mail_tarifs) + '</a>');
    if (tr(s.lien_texte) && tr(s.lien_url)) links.push('<a class="linkline" href="#">' + inline(s.lien_texte) + '</a>');
    if (links.length) parts.push('<div class="actions">' + links.join('') + '</div>');
    return '<section class="' + cls + '"' + sid + '><div class="f-media">' + media + '</div><div class="f-text">' + parts.join('') + '</div></section>';
  }
  function hero(h, first, A) {
    h = h || {};
    var dark = h.style !== 'tinted';
    var t = inline(h.titre);
    if (tr(h.titre_orange)) t += '<br><span class="accent">' + inline(h.titre_orange) + '</span>';
    var out = ['<span class="eyebrow">' + inline(h.surtitre) + '</span>', h.condense ? '<h1 class="condensed">' + t + '</h1>' : '<h1>' + t + '</h1>'];
    if (tr(h.chapo)) out.push('<p class="lead">' + inline(h.chapo) + '</p>');
    if (tr(h.texte)) out.push('<p>' + inline(h.texte) + '</p>');
    var infos = (h.infos || []).filter(function (i) { return tr(i); });
    if (infos.length) out.push('<ul class="hero-infos">' + infos.map(function (i) { return '<li>' + inline(i) + '</li>'; }).join('') + '</ul>');
    if (h.capacite) out.push('<p class="capacity">' + (parseInt(S().capacite_salle, 10) || 0) + '<span>personnes</span></p>');
    if (tr(h.bouton) && first) out.push('<div class="actions"><a class="' + (dark ? 'button' : 'button ink') + '" href="#">' + inline(h.bouton) + '</a></div>');
    return '<section class="page-hero ' + (dark ? 'dark' : 'tinted') + '"><div class="hero-text">' + out.join('') + '</div><figure>' + img(h.photo, A, true) + '</figure></section>';
  }

  // ------------------------------------------------------------ pages
  function sectionPage(d, A) {
    var secs = d.sections || [];
    var anchors = secs.map(function (s) { return tr(s.ancre); }).filter(Boolean);
    var body = hero(d.hero, anchors[0] || '', A);
    var jump = secs.filter(function (s) { return tr(s.ancre) && tr(s.menu); });
    if (jump.length > 1) body += '<nav class="jump wrap">' + jump.map(function (s) { return '<a href="#">' + inline(s.menu) + '</a>'; }).join('') + '</nav>';
    body += secs.map(function (s, i) { return feature(s, i, A); }).join('') + cta(d.mail_sujet);
    return body;
  }
  function homePage(d, A) {
    var s = S();
    var CATS = ['STUDIO.', 'RÉPÉTITION.', 'SCHOOL.', 'LA SALLE.'];
    var cats = (d.categories || []);
    var catHtml = CATS.map(function (def, i) {
      var c = cats[i] || {};
      return '<a class="cat" href="#">' + img({ src: c.photo, alt: '' }, A, true) + '<span class="cat-name">' + inline(c.nom || def) + '</span></a>';
    }).join('');
    var suffix = tr(d.surtitre_ordi) ? '<span class="d-only">' + inline(d.surtitre_ordi) + '</span>' : '';
    var door = d.porte_ordi ? '<div class="door-box"><img class="door" src="' + attr(A(d.porte_ordi)) + '" alt="' + attr(d.porte_alt) + '"></div>' : '';
    return '<div class="home-opening"><section class="home-hero">' + door +
      '<div class="wrap"><span class="eyebrow">' + inline(d.surtitre) + suffix + '</span><h1>' + inline(d.titre) + '</h1></div></section>' +
      '<nav class="cats">' + catHtml + '</nav></div>' +
      '<section class="dark"><div class="wrap practical">' +
      '<div><span class="eyebrow">Infos pratiques</span><h2>' + inline(d.infos_titre) + '</h2></div>' +
      '<div><span class="eyebrow">' + inline(d.infos_horaires_label) + '</span><p class="big">' + inline(s.horaires) + '</p><p>' + inline(s.horaires_detail) + '</p></div>' +
      '<div><span class="eyebrow">Réserver</span><p class="big"><a href="#">' + esc(tel()) + '</a></p><p>' + inline(d.infos_reserver_texte) + '</p></div>' +
      '<div><span class="eyebrow">Adresse</span><p class="big">' + esc(rue()) + '<br>' + esc(cp()) + ' ' + esc(ville()) + '</p><p><a href="#">' + inline(d.infos_itineraire) + '</a></p></div>' +
      '</div></section>' + cta('Eightball');
  }
  function contactPage(c) {
    var s = S();
    return '<section class="contact-hero wrap"><span class="eyebrow">' + inline(c.surtitre) + '</span><h1>' + inline(c.titre) + '</h1><p>' + inline(c.texte) + '</p></section>' +
      '<section class="contact-grid wrap">' +
      '<div><span class="eyebrow">Téléphone</span><a class="big-link" href="#">' + esc(tel()) + '</a><p>' + inline(c.tel_texte) + '</p></div>' +
      '<div><span class="eyebrow">Email</span><a class="big-link" href="#">' + esc(mail()) + '</a><p>' + inline(c.mail_texte) + '</p></div>' +
      '<div><span class="eyebrow">Adresse</span><h2>' + esc(rue()) + '<br>' + esc(cp()) + ' ' + esc(ville()) + inline(c.adresse_complement) + '</h2><a class="linkline" href="#">Ouvrir l’itinéraire</a></div>' +
      '<div><span class="eyebrow">Instagram</span><a class="big-link" href="#">' + esc(s.instagram_nom) + '</a><p>' + inline(c.insta_texte) + '</p></div>' +
      '<div><span class="eyebrow">Horaires des studios</span><h2>' + inline(s.horaires) + '</h2><p>' + inline(s.horaires_detail) + '</p></div>' +
      '</section>';
  }
  function legalPage(d) {
    return '<section class="wrap"><div class="prose"><h1>' + inline(d.titre) + '</h1>' + prose(d.texte) + '</div></section>';
  }

  // ------------------------------------------------------------ cadre d'aperçu (Ordinateur / Téléphone)
  // La page est affichée dans un cadre à la vraie largeur d'un écran (1280 px ou 390 px), réduit pour
  // tenir dans la colonne : la mise en page est exactement celle du site à cette taille.
  var DEVICES = { ordi: { w: 1280, h: 800, label: 'Ordinateur' }, tel: { w: 390, h: 844, label: 'Téléphone' } };
  var device = 'ordi';
  try { device = localStorage.getItem('ebs-apercu') || 'ordi'; } catch (e) {}

  var BAR = 'display:flex;gap:6px;align-items:center;justify-content:center;padding:10px 0 12px;font:600 13px/1 system-ui,sans-serif;color:#50524a';
  function btn(on) {
    return 'cursor:pointer;border:1px solid #20221e;padding:7px 14px;font:600 13px/1 system-ui,sans-serif;' +
      (on ? 'background:#20221e;color:#f1efe8' : 'background:transparent;color:#20221e');
  }

  function makePreview(kind) {
    return createClass({
      getInitialState: function () { return { device: device, w: 0, h: 0 }; },
      componentDidMount: function () {
        var self = this;
        this.onResize = function () { self.measure(); };
        (this.box.ownerDocument.defaultView || window).addEventListener('resize', this.onResize);
        this.measure();
        ready.then(function () { self.paint(true); });
      },
      componentWillUnmount: function () {
        (this.box.ownerDocument.defaultView || window).removeEventListener('resize', this.onResize);
      },
      componentDidUpdate: function () { this.paint(false); },
      measure: function () {
        if (!this.box) return;
        var win = this.box.ownerDocument.defaultView || window;
        var w = this.box.clientWidth, h = win.innerHeight - 60;
        if (w !== this.state.w || h !== this.state.h) this.setState({ w: w, h: h });
      },
      setDevice: function (d) {
        device = d;
        try { localStorage.setItem('ebs-apercu', d); } catch (e) {}
        this.setState({ device: d });
      },
      html: function () {
        var data = this.props.entry.getIn(['data']);
        data = data && data.toJS ? data.toJS() : {};
        var getAsset = this.props.getAsset;
        var A = function (p) { if (!p) return ''; try { var a = getAsset(p); return a ? String(a) : p; } catch (e) { return p; } };
        var active = '', body = '', home = false;
        var saved = DATA.site;
        if (kind === 'site') { DATA.site = Object.assign({}, saved, data); body = contactPage(DATA.contact || {}); active = 'contact.html'; }
        else if (kind === 'accueil') { body = homePage(data, A); active = 'index.html'; home = true; }
        else if (kind === 'contact') { body = contactPage(data); active = 'contact.html'; }
        else if (kind === 'legal') { body = legalPage(data); }
        else { body = sectionPage(data, A); active = kind + '.html'; }
        var out = { body: nbsp(header(active) + '<main id="main">' + body + '</main>' + footer()), home: home };
        DATA.site = saved;  // les coordonnées modifiées mais pas publiées ne débordent pas sur les autres pages
        return out;
      },
      paint: function (force) {
        var f = this.frame;
        if (!f) return;
        var page = this.html();
        var doc = f.contentDocument;
        // Premier affichage : le document complet. Ensuite on ne remplace que le contenu (pas de clignotement,
        // la position de défilement est gardée).
        if (force || !doc || !doc.body || !doc.body.getAttribute('data-ok')) {
          var base = location.origin + '/';
          f.srcdoc = '<!doctype html><html lang="fr" class="js' + (page.home ? ' home' : '') + '"><head><meta charset="utf-8">' +
            '<meta name="viewport" content="width=device-width,initial-scale=1"><base href="' + base + '" target="_blank">' +
            '<link rel="stylesheet" href="' + base + 'assets/style.css?v=' + (DATA.css_v || '') + '">' +
            '<style>a{pointer-events:none}html{scrollbar-width:thin}</style></head><body data-ok="1">' + page.body + '</body></html>';
          return;
        }
        doc.documentElement.classList.toggle('home', page.home);
        doc.body.innerHTML = page.body;
        doc.body.setAttribute('data-ok', '1');
      },
      render: function () {
        var self = this;
        var dv = DEVICES[this.state.device] || DEVICES.ordi;
        var avail = Math.max(200, this.state.w || 600);
        var scale = Math.min(1, avail / dv.w);
        var fh = dv.h;  // la hauteur d'un vrai écran : on fait défiler la page à l'intérieur
        return h('div', { ref: function (el) { self.box = el; }, style: { background: '#ecebe6', minHeight: '100%', margin: '-1px' } },
          h('div', { style: parseStyle(BAR) },
            h('span', { style: { marginRight: '6px' } }, 'Aperçu :'),
            Object.keys(DEVICES).map(function (k) {
              return h('button', { key: k, type: 'button', style: parseStyle(btn(self.state.device === k)), onClick: function () { self.setDevice(k); } }, DEVICES[k].label);
            })),
          h('div', { style: { width: Math.round(dv.w * scale) + 'px', height: Math.round(fh * scale) + 'px', margin: '0 auto', overflow: 'hidden', boxShadow: '0 1px 6px rgba(0,0,0,.18)', background: '#d9d7cf' } },
            h('iframe', {
              key: this.state.device,
              ref: function (el) { if (el && el !== self.frame) { self.frame = el; setTimeout(function () { self.paint(true); }, 0); } },
              title: 'Aperçu de la page',
              style: { width: dv.w + 'px', height: fh + 'px', border: 0, display: 'block', transform: 'scale(' + scale + ')', transformOrigin: '0 0' }
            })),
          h('p', { style: { font: '12px/1.4 system-ui,sans-serif', color: '#7a7b72', textAlign: 'center', margin: '10px 16px 16px' } },
            'Aperçu fidèle de la page. Les liens sont désactivés ici. Les espaces insécables et les photos optimisées sont ajoutés à la publication.'));
      }
    });
  }
  function parseStyle(css) {
    var o = {};
    css.split(';').forEach(function (d) {
      var i = d.indexOf(':');
      if (i < 0) return;
      var k = d.slice(0, i).trim().replace(/-([a-z])/g, function (m, c) { return c.toUpperCase(); });
      o[k] = d.slice(i + 1).trim();
    });
    return o;
  }

  ['studios', 'repetition', 'school', 'salle'].forEach(function (n) { CMS.registerPreviewTemplate(n, makePreview(n)); });
  CMS.registerPreviewTemplate('accueil', makePreview('accueil'));
  CMS.registerPreviewTemplate('contact', makePreview('contact'));
  CMS.registerPreviewTemplate('mentions', makePreview('legal'));
  CMS.registerPreviewTemplate('confidentialite', makePreview('legal'));
  CMS.registerPreviewTemplate('site', makePreview('site'));
})();
