/* yatirimci.js — Yatırımcı paneli + yayın isteği akışı.
   index.html içinde app.js'den SONRA yüklenmelidir. */
(function () {
  'use strict';

  const API = '/api';

  // ------------------------------------------------------------ Yardımcılar
  function kacis(metin) {
    return String(metin ?? '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));
  }

  function kisalt(metin, uzunluk) {
    const m = String(metin ?? '');
    return m.length > uzunluk ? m.slice(0, uzunluk).trimEnd() + '…' : m;
  }

  function jwtErisimMi(deger) {
    if (typeof deger !== 'string') return false;
    const parcalar = deger.split('.');
    if (parcalar.length !== 3) return false;
    try {
      const yuk = JSON.parse(atob(parcalar[1].replace(/-/g, '+').replace(/_/g, '/')));
      return yuk.token_type === 'access';
    } catch (_) {
      return false;
    }
  }

  // app.js'in token'ı hangi anahtarla sakladığını bilmediğimiz için depoları tarar.
  function tokenBul() {
    for (const depo of [localStorage, sessionStorage]) {
      for (let i = 0; i < depo.length; i++) {
        const ham = depo.getItem(depo.key(i));
        if (jwtErisimMi(ham)) return ham;
        try {
          const nesne = JSON.parse(ham);
          if (nesne && jwtErisimMi(nesne.access)) return nesne.access;
        } catch (_) { /* JSON değil */ }
      }
    }
    return null;
  }

  async function apiIstek(yol, secenekler = {}) {
    const token = tokenBul();
    const yanit = await fetch(API + yol, {
      ...secenekler,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: 'Bearer ' + token } : {}),
        ...(secenekler.headers || {}),
      },
    });
    let veri = null;
    try { veri = await yanit.json(); } catch (_) { /* gövde yok */ }
    if (!yanit.ok) {
      if (yanit.status === 401) throw new Error('Oturum süresi dolmuş. Lütfen yeniden giriş yapın.');
      if (yanit.status === 403) throw new Error((veri && veri.detail) || 'Bu işlem için yetkiniz yok.');
      throw new Error((veri && (veri.detail || JSON.stringify(veri))) || 'İstek başarısız (' + yanit.status + ')');
    }
    return veri;
  }

  function listeyeCevir(veri) {
    return Array.isArray(veri) ? veri : ((veri && veri.results) || []);
  }

  function bildir(mesaj, hata) {
    const eski = document.getElementById('yatirimciBildirim');
    if (eski) eski.remove();
    const kutu = document.createElement('div');
    kutu.id = 'yatirimciBildirim';
    kutu.className = 'fixed bottom-6 right-6 z-[120] px-4 py-3 rounded-lg text-xs font-medium shadow-lg ' +
      (hata ? 'bg-red-600 text-white' : 'bg-slate-900 text-white');
    kutu.textContent = mesaj;
    document.body.appendChild(kutu);
    setTimeout(() => kutu.remove(), 4500);
  }

  function ekranGozle(ekranId, yukle) {
    const el = document.getElementById(ekranId);
    if (!el) return;
    let onceki = el.classList.contains('active');
    new MutationObserver(() => {
      const simdi = el.classList.contains('active');
      if (simdi && !onceki) yukle();
      onceki = simdi;
    }).observe(el, { attributes: true, attributeFilter: ['class'] });
    if (onceki) yukle();
  }

  // ------------------------------------------------ Gmail / mailto bağlantıları
  function mailMetni(r) {
    return {
      konu: 'Venture Analytics: ' + r.report_id_code + ' kodlu rapor hakkında',
      govde:
        'Merhaba,\n\nVenture Analytics platformunda yayınladığınız ' + r.report_id_code +
        ' kodlu girişim raporunu inceledim ve sizinle görüşmek istiyorum.\n\nİyi çalışmalar.',
    };
  }

  function gmailLinki(r) {
    const m = mailMetni(r);
    return 'https://mail.google.com/mail/?view=cm&fs=1&to=' + encodeURIComponent(r.girisimci_email) +
      '&su=' + encodeURIComponent(m.konu) + '&body=' + encodeURIComponent(m.govde);
  }

  function mailtoLinki(r) {
    const m = mailMetni(r);
    return 'mailto:' + r.girisimci_email + '?subject=' + encodeURIComponent(m.konu) +
      '&body=' + encodeURIComponent(m.govde);
  }

  function epostaBlogu(r) {
    if (!r.girisimci_email) {
      return '<span class="text-[11px] text-slate-400">İletişim bilgisi paylaşılmamış</span>';
    }
    return '<div class="flex flex-col">' +
      '<a href="' + kacis(gmailLinki(r)) + '" target="_blank" rel="noopener noreferrer" ' +
      'class="text-xs font-semibold text-blue-600 hover:underline break-all">' +
      '<i class="fa-solid fa-envelope mr-1"></i>' + kacis(r.girisimci_email) + '</a>' +
      '<a href="' + kacis(mailtoLinki(r)) + '" class="text-[10px] text-slate-400 hover:text-slate-600">' +
      'Gmail açılmazsa: varsayılan mail uygulaması</a></div>';
  }

  // --------------------------------------------------------- Yatırımcı paneli
  function yatirimciKarti(r) {
    return '<article class="bg-white border border-slate-200 p-5 rounded-xl space-y-3">' +
      '<div class="flex items-start justify-between gap-3">' +
        '<div><span class="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">' +
        kacis(r.sektor_adi) + '</span>' +
        '<p class="text-[11px] text-slate-400 mt-1">' + kacis(r.report_id_code) + '</p></div>' +
        '<div class="text-right"><div class="text-2xl font-bold text-slate-900">' + kacis(r.market_score) + '</div>' +
        '<div class="text-[11px] text-slate-500">' + kacis(r.skor_etiketi) + '</div></div>' +
      '</div>' +
      '<p class="text-xs text-slate-600 leading-relaxed">' + kacis(kisalt(r.fikir_ozeti, 220)) + '</p>' +
      '<div class="flex items-center justify-between gap-3 flex-wrap pt-3 border-t border-slate-100">' +
        epostaBlogu(r) +
        '<button data-eylem="detay" data-id="' + kacis(r.id) + '" ' +
        'class="bg-slate-900 hover:bg-black text-white px-3 py-1.5 rounded-lg text-xs font-medium transition">' +
        'Raporu İncele</button>' +
      '</div></article>';
  }

  async function sektorleriYukle() {
    const secim = document.getElementById('investorSectorFilter');
    if (!secim || secim.options.length > 1) return;
    try {
      const sektorler = listeyeCevir(await apiIstek('/sectors/'));
      sektorler.forEach((s) => {
        const o = document.createElement('option');
        o.value = s.value;
        o.textContent = s.label;
        secim.appendChild(o);
      });
    } catch (_) { /* filtre olmadan da çalışır */ }
  }

  async function yatirimciRaporlariniYukle() {
    const kap = document.getElementById('investorCardsContainer');
    if (!kap) return;
    const arama = (document.getElementById('investorSearchInput')?.value || '').trim();
    const sektor = document.getElementById('investorSectorFilter')?.value || '';
    const p = new URLSearchParams();
    if (arama) p.set('q', arama);
    if (sektor) p.set('sector', sektor);

    kap.innerHTML = '<div class="bg-white border border-slate-200 p-5 rounded-xl text-xs text-slate-400">Yükleniyor...</div>';
    try {
      const liste = listeyeCevir(await apiIstek('/investor/reports/' + (p.toString() ? '?' + p : '')));
      kap.innerHTML = liste.length
        ? liste.map(yatirimciKarti).join('')
        : '<div class="bg-white border border-slate-200 p-5 rounded-xl text-xs text-slate-400 md:col-span-2">' +
          'Henüz yayınlanmış rapor yok.</div>';
    } catch (h) {
      kap.innerHTML = '<div class="bg-red-50 border border-red-200 p-5 rounded-xl text-xs text-red-700 md:col-span-2">' +
        kacis(h.message) + '</div>';
    }
  }

  // app.js içindeki eski işleyicinin yerine geçer
  window.handleInvestorSearch = function (olay) {
    if (olay) olay.preventDefault();
    yatirimciRaporlariniYukle();
  };

  function bolum(baslik, metin) {
    return '<section><h4 class="text-xs font-bold text-slate-900 mb-1">' + kacis(baslik) + '</h4>' +
      '<p class="text-xs text-slate-600 leading-relaxed whitespace-pre-line">' + kacis(metin) + '</p></section>';
  }

  function modalKapat() {
    const m = document.getElementById('yatirimciModal');
    if (m) m.remove();
  }

  function modalAc(icerik) {
    modalKapat();
    const m = document.createElement('div');
    m.id = 'yatirimciModal';
    m.className = 'fixed inset-0 z-[100] bg-black/40 flex items-center justify-center p-4';
    m.innerHTML = '<div class="bg-white rounded-2xl max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4">' +
      icerik + '</div>';
    m.addEventListener('click', (e) => { if (e.target === m) modalKapat(); });
    document.body.appendChild(m);
  }
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') modalKapat(); });

  async function raporDetayiAc(id) {
    try {
      const r = await apiIstek('/investor/reports/' + encodeURIComponent(id) + '/');
      modalAc(
        '<div class="flex items-start justify-between gap-3">' +
          '<div><h3 class="text-base font-bold text-slate-900">' + kacis(r.sektor_adi) + ' — ' + kacis(r.report_id_code) + '</h3>' +
          '<p class="text-xs text-slate-500">Pazar Uyum Skoru: <b>' + kacis(r.market_score) + '</b> · ' + kacis(r.skor_etiketi) +
          (r.accuracy != null ? ' · Doğruluk: %' + kacis(r.accuracy) : '') + '</p></div>' +
          '<button data-eylem="modal-kapat" class="text-slate-400 hover:text-slate-900 text-lg leading-none">&times;</button>' +
        '</div>' +
        bolum('İş Fikri', r.fikir_ozeti) +
        bolum('Hedef Kitle', r.hedef_kitle) +
        bolum('Gelir Modeli', r.gelir_modeli) +
        bolum('Pazar Büyüklüğü', r.pazar_buyuklugu) +
        bolum('Rekabet Durumu', r.rekabet_durumu) +
        bolum('Finansal Öngörü', r.finansal_ongoru) +
        '<div class="pt-3 border-t border-slate-100"><p class="text-[11px] text-slate-500 mb-1">Girişimci ile iletişim</p>' +
        epostaBlogu(r) + '</div>'
      );
    } catch (h) {
      bildir(h.message, true);
    }
  }

  // ------------------------------------------------- Girişimci: yayın isteklerim
  const DURUM_STIL = {
    yok: 'bg-slate-100 text-slate-600',
    beklemede: 'bg-amber-100 text-amber-700',
    onaylandi: 'bg-emerald-100 text-emerald-700',
    reddedildi: 'bg-red-100 text-red-700',
  };

  function yayinKarti(r, email) {
    let eylem = '';
    if (r.yayin_durumu === 'yok' || r.yayin_durumu === 'reddedildi') {
      eylem =
        (r.yayin_durumu === 'reddedildi' && r.red_nedeni
          ? '<p class="text-[11px] text-red-600">Red nedeni: ' + kacis(r.red_nedeni) + '</p>' : '') +
        '<label class="flex items-start space-x-2 text-[11px] text-slate-600 cursor-pointer">' +
          '<input type="checkbox" id="izin-' + kacis(r.id) + '" class="mt-0.5 accent-slate-900">' +
          '<span>Raporumun ve e-posta adresimin (<b>' + kacis(email) + '</b>) onaylandıktan sonra ' +
          'yatırımcılara gösterilmesine izin veriyorum.</span></label>' +
        '<button data-eylem="istek" data-id="' + kacis(r.id) + '" ' +
        'class="bg-slate-900 hover:bg-black text-white px-3 py-1.5 rounded-lg text-xs font-medium transition">' +
        'Yatırımcılara Yayın İsteği Gönder</button>';
    } else if (r.yayin_durumu === 'beklemede') {
      eylem = '<p class="text-[11px] text-slate-500">Admin onayı bekleniyor.</p>' +
        '<button data-eylem="geri-cek" data-id="' + kacis(r.id) + '" ' +
        'class="border border-slate-300 text-slate-700 px-3 py-1.5 rounded-lg text-xs font-medium hover:border-slate-900 transition">' +
        'İsteği Geri Çek</button>';
    } else {
      eylem = '<p class="text-[11px] text-slate-500">Raporunuz ve e-postanız yatırımcılara görünüyor.</p>' +
        '<button data-eylem="geri-cek" data-id="' + kacis(r.id) + '" ' +
        'class="border border-slate-300 text-slate-700 px-3 py-1.5 rounded-lg text-xs font-medium hover:border-slate-900 transition">' +
        'Yayından Kaldır</button>';
    }
    return '<article class="bg-white border border-slate-200 p-5 rounded-xl space-y-3">' +
      '<div class="flex items-start justify-between gap-3">' +
        '<div><p class="text-xs font-semibold text-slate-900">' + kacis(r.report_id_code) + ' · ' + kacis(r.sektor) + '</p>' +
        '<p class="text-[11px] text-slate-500 mt-1">' + kacis(kisalt(r.fikir_ozeti, 140)) + '</p></div>' +
        '<span class="text-[11px] font-semibold px-2 py-0.5 rounded-full whitespace-nowrap ' +
        (DURUM_STIL[r.yayin_durumu] || DURUM_STIL.yok) + '">' + kacis(r.yayin_durumu_etiketi) + '</span>' +
      '</div>' +
      '<div class="space-y-2 pt-3 border-t border-slate-100">' + eylem + '</div></article>';
  }

  async function yayinRaporlariniYukle() {
    const kap = document.getElementById('yayinListesi');
    if (!kap) return;
    kap.innerHTML = '<div class="bg-white border border-slate-200 p-5 rounded-xl text-xs text-slate-400">Yükleniyor...</div>';
    try {
      const [raporlar, ben] = await Promise.all([apiIstek('/yayin/raporlarim/'), apiIstek('/me/')]);
      const liste = listeyeCevir(raporlar);
      kap.innerHTML = liste.length
        ? liste.map((r) => yayinKarti(r, ben.email)).join('')
        : '<div class="bg-white border border-slate-200 p-5 rounded-xl text-xs text-slate-400 md:col-span-2">' +
          'Henüz analiz raporunuz yok. Önce "Analiz Formu" ekranından bir analiz oluşturun.</div>';
    } catch (h) {
      kap.innerHTML = '<div class="bg-red-50 border border-red-200 p-5 rounded-xl text-xs text-red-700 md:col-span-2">' +
        kacis(h.message) + '</div>';
    }
  }

  async function yayinIstegiGonder(id, dugme) {
    const kutu = document.getElementById('izin-' + id);
    if (!kutu || !kutu.checked) {
      bildir('Devam etmek için e-posta paylaşım iznini işaretleyin.', true);
      return;
    }
    dugme.disabled = true;
    try {
      await apiIstek('/reports/' + encodeURIComponent(id) + '/yayin-istegi/', {
        method: 'POST', body: JSON.stringify({ izin: true }),
      });
      bildir('İsteğiniz admin onayına gönderildi.');
      await yayinRaporlariniYukle();
    } catch (h) {
      bildir(h.message, true);
      dugme.disabled = false;
    }
  }

  async function istegiGeriCek(id, dugme) {
    if (!confirm('Raporunuz yatırımcı panelinden kaldırılacak. Devam edilsin mi?')) return;
    dugme.disabled = true;
    try {
      await apiIstek('/reports/' + encodeURIComponent(id) + '/istegi-geri-cek/', { method: 'POST' });
      bildir('İstek geri çekildi.');
      await yayinRaporlariniYukle();
    } catch (h) {
      bildir(h.message, true);
      dugme.disabled = false;
    }
  }

  // ------------------------------------------------------------ Olay yönetimi
  document.addEventListener('click', (e) => {
    const dugme = e.target.closest('[data-eylem]');
    if (!dugme) return;
    const { eylem, id } = dugme.dataset;
    if (eylem === 'detay') raporDetayiAc(id);
    else if (eylem === 'istek') yayinIstegiGonder(id, dugme);
    else if (eylem === 'geri-cek') istegiGeriCek(id, dugme);
    else if (eylem === 'modal-kapat') modalKapat();
  });

  document.addEventListener('DOMContentLoaded', () => {
    ekranGozle('screen-investor', () => { sektorleriYukle(); yatirimciRaporlariniYukle(); });
    ekranGozle('screen-yayin', yayinRaporlariniYukle);
  });
})();