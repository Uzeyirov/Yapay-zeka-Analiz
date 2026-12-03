const API_BASE = '/api';

const ROLE_LABELS = {
    girisimci: 'Girişimci',
    yatirimci: 'Yatırımcı',
    yonetici: 'Yönetici',
};

let currentUser = null;
let activeReport = null;
let activeReportIsInvestor = false;
let myReportsCache = [];
let investorReportsCache = [];

function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function showAlert(message, type = 'info') {
    const banner = document.getElementById('alertBanner');
    const box = document.getElementById('alertBox');
    const text = document.getElementById('alertText');
    text.textContent = message;

    box.className = 'rounded-xl px-4 py-2.5 text-xs font-medium border flex items-center justify-between ';
    if (type === 'error') {
        box.className += 'bg-red-50 text-red-800 border-red-200';
    } else if (type === 'success') {
        box.className += 'bg-emerald-50 text-emerald-800 border-emerald-200';
    } else {
        box.className += 'bg-white text-slate-800 border-slate-200';
    }
    banner.classList.remove('hidden');
}

function hideAlert() {
    document.getElementById('alertBanner').classList.add('hidden');
}

function getAccessToken() {
    return localStorage.getItem('va_access');
}

function getRefreshToken() {
    return localStorage.getItem('va_refresh');
}

function saveTokens(access, refresh) {
    if (access) localStorage.setItem('va_access', access);
    if (refresh) localStorage.setItem('va_refresh', refresh);
}

function clearTokens() {
    localStorage.removeItem('va_access');
    localStorage.removeItem('va_refresh');
}

function updateSessionUI() {
    const box = document.getElementById('headerSessionBox');
    const label = document.getElementById('headerUserLabel');
    if (currentUser) {
        box.classList.remove('hidden');
        box.classList.add('flex');
        const roleText = ROLE_LABELS[currentUser.role] || currentUser.role;
        label.textContent = `${currentUser.name} (${roleText})`;
    } else {
        box.classList.add('hidden');
        box.classList.remove('flex');
        label.textContent = '';
    }
}

async function refreshToken() {
    const refresh = getRefreshToken();
    if (!refresh) return false;
    const res = await fetch(`${API_BASE}/auth/refresh/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh }),
    });
    if (!res.ok) return false;
    const data = await res.json();
    saveTokens(data.access, data.refresh || refresh);
    return true;
}

async function apiRequest(path, options = {}, allowRetry = true) {
    const headers = { ...(options.headers || {}) };
    if (!headers['Content-Type']) headers['Content-Type'] = 'application/json';
    const token = getAccessToken();
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
    if (res.status === 401 && allowRetry && getRefreshToken()) {
        const ok = await refreshToken();
        if (ok) return apiRequest(path, options, false);
    }
    return res;
}

function parseApiError(data) {
    if (!data) return 'İşlem başarısız oldu.';
    if (typeof data === 'string') return data;
    if (data.detail) return data.detail;
    return Object.entries(data)
        .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : v}`)
        .join(' | ');
}

function selectLoginRole(role) {
    const ent = document.getElementById('roleCardEntrepreneur');
    const inv = document.getElementById('roleCardInvestor');
    const radioEnt = ent.querySelector('input');
    const radioInv = inv.querySelector('input');

    if (role === 'yatirimci') {
        radioInv.checked = true;
        inv.className = 'cursor-pointer border border-slate-900 bg-slate-900 text-white rounded-lg p-2.5 flex items-center justify-center space-x-2 text-xs font-medium transition';
        ent.className = 'cursor-pointer border border-slate-200 bg-white text-slate-700 rounded-lg p-2.5 flex items-center justify-center space-x-2 text-xs font-medium hover:border-slate-400 transition';
    } else {
        radioEnt.checked = true;
        ent.className = 'cursor-pointer border border-slate-900 bg-slate-900 text-white rounded-lg p-2.5 flex items-center justify-center space-x-2 text-xs font-medium transition';
        inv.className = 'cursor-pointer border border-slate-200 bg-white text-slate-700 rounded-lg p-2.5 flex items-center justify-center space-x-2 text-xs font-medium hover:border-slate-400 transition';
    }
}

function toggleAuthMode(isRegister) {
    document.getElementById('loginForm').classList.toggle('hidden', isRegister);
    document.getElementById('registerForm').classList.toggle('hidden', !isRegister);
    document.getElementById('authTitle').textContent = isRegister ? 'Yeni Hesap Oluşturun' : 'Hesabınıza Giriş Yapın';
    document.getElementById('authSubtitle').textContent = isRegister ? 'Girişimci veya yatırımcı olarak kaydolun' : 'Platforma erişmek için bilgilerinizi girin';
    hideAlert();
}

function updateNavActive(screenId) {
    document.querySelectorAll('.nav-screen-btn').forEach((btn) => {
        const isActive = btn.id === `btn-${screenId}`;
        btn.classList.toggle('bg-white', isActive);
        btn.classList.toggle('text-black', isActive);
        btn.classList.toggle('shadow-xs', isActive);
    });
}

async function switchScreen(screenId) {
    if (screenId !== 'screen-login' && !currentUser) {
        const restored = await tryRestoreSession();
        if (!restored) {
            showAlert('Lütfen önce giriş yapın.', 'info');
            screenId = 'screen-login';
        }
    }

    document.querySelectorAll('.screen').forEach((sec) => {
        sec.classList.toggle('active', sec.id === screenId);
    });
    updateNavActive(screenId);

    if (screenId === 'screen-dashboard' && currentUser) {
        await loadDashboardData();
    } else if (screenId === 'screen-form' && currentUser) {
        await loadSectors();
    } else if (screenId === 'screen-result' && activeReport) {
        renderResultScreen(activeReport);
    } else if (screenId === 'screen-report' && activeReport) {
        renderReportScreen(activeReport, activeReportIsInvestor);
    } else if (screenId === 'screen-investor' && currentUser) {
        await loadInvestorReports(document.getElementById('investorSearchInput').value.trim());
    }
}

async function handleLogin(e) {
    e.preventDefault();
    hideAlert();
    const email = document.getElementById('loginEmail').value.trim();
    const password = document.getElementById('loginPassword').value;

    const res = await fetch(`${API_BASE}/auth/login/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
    });
    const data = await res.json();
    if (!res.ok) {
        showAlert(parseApiError(data), 'error');
        return;
    }

    saveTokens(data.access, data.refresh);
    currentUser = data.user;
    updateSessionUI();
    await loadSectors();

    showAlert(`Hoş geldiniz, ${currentUser.name}.`, 'success');
    if (currentUser.role === 'yatirimci') {
        await switchScreen('screen-investor');
    } else {
        await switchScreen('screen-dashboard');
    }
}

async function handleRegister(e) {
    e.preventDefault();
    hideAlert();
    const payload = {
        full_name: document.getElementById('regName').value.trim(),
        email: document.getElementById('regEmail').value.trim(),
        password: document.getElementById('regPassword').value,
        role: document.getElementById('regRole').value,
    };

    const res = await fetch(`${API_BASE}/auth/register/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
        showAlert(parseApiError(data), 'error');
        return;
    }

    showAlert('Kayıt tamamlandı. Şimdi giriş yapabilirsiniz.', 'success');
    document.getElementById('registerForm').reset();
    document.getElementById('loginEmail').value = payload.email;
    toggleAuthMode(false);
}

function logoutUser() {
    clearTokens();
    currentUser = null;
    activeReport = null;
    activeReportIsInvestor = false;
    myReportsCache = [];
    investorReportsCache = [];
    updateSessionUI();
    switchScreen('screen-login');
    showAlert('Çıkış yapıldı.', 'info');
}

async function tryRestoreSession() {
    if (!getAccessToken() && !getRefreshToken()) return false;
    const res = await apiRequest('/me/');
    if (!res.ok) {
        clearTokens();
        currentUser = null;
        updateSessionUI();
        return false;
    }
    currentUser = await res.json();
    updateSessionUI();
    return true;
}

async function loadSectors() {
    const select = document.getElementById('formSector');
    const res = await apiRequest('/sectors/');
    if (!res.ok) return;
    const sectors = await res.json();
    if (!Array.isArray(sectors) || !sectors.length) {
        select.innerHTML = '<option value="">Aktif sektör bulunamadı</option>';
        return;
    }
    select.innerHTML =
        '<option value="">Sektör seçin</option>' +
        sectors.map((s) => `<option value="${escapeHtml(s.value)}">${escapeHtml(s.label)}</option>`).join('');
}

function formatDate(isoStr) {
    if (!isoStr) return '-';
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleDateString('tr-TR', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

async function loadDashboardData() {
    const [dashRes, repRes] = await Promise.all([
        apiRequest('/dashboard/'),
        apiRequest('/reports/'),
    ]);

    if (dashRes.ok) {
        const dash = await dashRes.json();
        document.getElementById('dashTotal').textContent = dash.total_analyses ?? 0;
        document.getElementById('dashAvgScore').innerHTML =
            `${escapeHtml(dash.average_score ?? 0)} <span class="text-xs text-slate-400 font-normal">/ 100</span>`;
        document.getElementById('dashAvgDuration').textContent = `${escapeHtml(dash.average_duration ?? 0)} sn`;
    }

    const tbody = document.getElementById('dashboardTableBody');
    if (!repRes.ok) {
        tbody.innerHTML = '<tr><td colspan="5" class="p-4 text-center text-slate-400">Raporlar yüklenemedi.</td></tr>';
        return;
    }

    myReportsCache = await repRes.json();
    if (!myReportsCache.length) {
        tbody.innerHTML = '<tr><td colspan="5" class="p-4 text-center text-slate-400">Kayıt yok.</td></tr>';
        return;
    }

    tbody.innerHTML = myReportsCache.map((r) => `
        <tr class="hover:bg-slate-50 transition">
            <td class="p-3.5 font-semibold text-slate-900">
                ${escapeHtml(r.startup_name || '-')}
                <span class="block text-[11px] font-normal text-slate-400">${escapeHtml(r.report_id_code || '')}</span>
            </td>
            <td class="p-3.5">${escapeHtml(r.sector_label || r.sector || '-')}</td>
            <td class="p-3.5 font-semibold text-slate-900">${escapeHtml(r.market_score ?? '-')} / 100</td>
            <td class="p-3.5 text-slate-500">${escapeHtml(formatDate(r.created_at))}</td>
            <td class="p-3.5 text-right space-x-2">
                <button onclick="openMyReportById(${Number(r.id)}, 'screen-result')" class="text-slate-700 hover:text-black font-medium underline">Sonuç</button>
                <button onclick="openMyReportById(${Number(r.id)}, 'screen-report')" class="text-slate-900 hover:underline font-semibold">Rapor</button>
            </td>
        </tr>
    `).join('');
}

function openMyReportById(reportId, targetScreen = 'screen-report') {
    const found = myReportsCache.find((item) => Number(item.id) === Number(reportId));
    if (!found) return;
    activeReport = found;
    activeReportIsInvestor = false;
    switchScreen(targetScreen);
}

async function handleCreateAnalysis(e) {
    e.preventDefault();
    hideAlert();
    const btn = document.getElementById('submitAnalysisBtn');
    btn.disabled = true;
    btn.textContent = 'Analiz yapılıyor...';

    const payload = {
        name: document.getElementById('formName').value.trim(),
        sector: document.getElementById('formSector').value,
        idea_summary: document.getElementById('formSummary').value.trim(),
        target_audience: document.getElementById('formAudience').value.trim(),
        revenue_model: document.getElementById('formRevenue').value.trim(),
    };

    try {
        const res = await apiRequest('/analyses/', {
            method: 'POST',
            body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) {
            showAlert(parseApiError(data), 'error');
            return;
        }
        activeReport = data;
        activeReportIsInvestor = false;
        document.getElementById('analysisForm').reset();
        showAlert(`Analiz tamamlandı (${data.report_id_code}).`, 'success');
        await switchScreen('screen-result');
    } finally {
        btn.disabled = false;
        btn.textContent = 'Analizi Başlat';
    }
}

function renderResultScreen(report) {
    document.getElementById('resTitle').textContent = report.startup_name || report.report_id_code || 'Analiz Sonucu';
    document.getElementById('resMeta').textContent =
        `${report.report_id_code || ''} • ${report.sector_label || report.sector || ''} • Süre: ${report.query_duration ?? '-'} sn`;
    document.getElementById('resScore').innerHTML =
        `${escapeHtml(report.market_score ?? '--')}<span class="text-base text-slate-400 font-normal"> / 100</span>`;
    document.getElementById('resScoreLabel').textContent = report.score_label || 'Değerlendirme';
    document.getElementById('resMarketSize').textContent = report.market_size_assessment || '-';
    document.getElementById('resCompetition').textContent = report.competition_assessment || '-';
}

function renderReportScreen(report, isInvestor = false) {
    document.getElementById('repTitle').textContent = isInvestor
        ? `Anonim Rapor • ${report.report_id_code || ''}`
        : `${report.startup_name || 'Analiz Raporu'} (${report.report_id_code || ''})`;
    document.getElementById('repMeta').textContent =
        `Sektör: ${report.sector_label || report.sector || '-'} • Skor: ${report.market_score ?? '-'}/100 • Tarih: ${formatDate(report.created_at)}`;

    document.getElementById('repMarketCompetition').innerHTML = `
        <div><strong class="text-slate-900">Pazar Büyüklüğü:</strong> ${escapeHtml(report.market_size_assessment || '-')}</div>
        <div><strong class="text-slate-900">Rekabet Durumu:</strong> ${escapeHtml(report.competition_assessment || '-')}</div>
    `;
    document.getElementById('repFinancial').textContent = report.financial_forecast || '-';
    document.getElementById('repModeLabel').textContent = isInvestor
        ? 'Yatırımcı Görünümü (Girişimci kimliği gizlidir)'
        : 'Girişimci Rapor Görünümü';
}

async function handleJsonExport() {
    if (!activeReport || !activeReport.id) {
        showAlert('Dışa aktarılacak rapor seçilmedi.', 'error');
        return;
    }
    const res = await apiRequest(`/reports/${activeReport.id}/export/?type=json`);
    if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        showAlert(parseApiError(errData), 'error');
        return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(activeReport.report_id_code || 'rapor').replace('#', '')}.json`;
    a.click();
    URL.revokeObjectURL(url);
    showAlert('JSON raporu indirildi.', 'success');
}

async function handlePdfExport() {
    if (!activeReport || !activeReport.id) {
        showAlert('Dışa aktarılacak rapor seçilmedi.', 'error');
        return;
    }
    const res = await apiRequest(`/reports/${activeReport.id}/export/?type=pdf`);
    if (res.status === 501) {
        const data = await res.json().catch(() => ({}));
        showAlert(data.detail || 'PDF dışa aktarma henüz hazır değil.', 'info');
        return;
    }
    if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        showAlert(parseApiError(errData), 'error');
        return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(activeReport.report_id_code || 'rapor').replace('#', '')}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
}

async function loadInvestorReports(query = '') {
    const container = document.getElementById('investorCardsContainer');
    const qParam = query ? `?q=${encodeURIComponent(query)}` : '';
    const res = await apiRequest(`/investor/reports/${qParam}`);

    if (res.status === 403) {
        container.innerHTML = `
            <div class="bg-white border border-slate-200 p-5 rounded-xl text-xs text-slate-500">
                Bu panel yalnızca yatırımcı ve yönetici hesapları içindir.
            </div>`;
        return;
    }
    if (!res.ok) {
        container.innerHTML = `
            <div class="bg-white border border-slate-200 p-5 rounded-xl text-xs text-slate-400">
                Onaylı raporlar yüklenemedi.
            </div>`;
        return;
    }

    investorReportsCache = await res.json();
    if (!investorReportsCache.length) {
        container.innerHTML = `
            <div class="bg-white border border-slate-200 p-5 rounded-xl text-xs text-slate-400">
                Kayıt yok.
            </div>`;
        return;
    }

    container.innerHTML = investorReportsCache.map((item) => `
        <div class="bg-white border border-slate-200 p-5 rounded-xl shadow-sm flex flex-col justify-between gap-4">
            <div>
                <div class="flex items-center justify-between gap-2 mb-2">
                    <span class="text-[11px] font-semibold bg-slate-100 text-slate-800 px-2.5 py-0.5 rounded-full">
                        ${escapeHtml(item.report_id_code || '')} • ${escapeHtml(item.sector_label || item.sector || '')}
                    </span>
                    <span class="text-xs font-bold text-slate-900">${escapeHtml(item.market_score ?? '-')} / 100</span>
                </div>
                <p class="text-xs text-slate-600 leading-relaxed">${escapeHtml(item.summary || '-')}</p>
            </div>
            <div class="flex items-center justify-between pt-3 border-t border-slate-100 text-xs">
                <span class="text-slate-400">${escapeHtml(formatDate(item.created_at))}</span>
                <button onclick="openInvestorReportDetail(${Number(item.id)})" class="bg-slate-900 hover:bg-black text-white px-3 py-1.5 rounded-lg font-medium transition">
                    Detayı Gör
                </button>
            </div>
        </div>
    `).join('');
}

async function openInvestorReportDetail(reportId) {
    const res = await apiRequest(`/investor/reports/${reportId}/`);
    if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        showAlert(parseApiError(errData), 'error');
        return;
    }
    activeReport = await res.json();
    activeReportIsInvestor = true;
    await switchScreen('screen-report');
}

async function handleInvestorSearch(e) {
    e.preventDefault();
    const q = document.getElementById('investorSearchInput').value.trim();
    await loadInvestorReports(q);
}

(async function bootstrap() {
    updateNavActive('screen-login');
    await tryRestoreSession();
})();