// ── State ──────────────────────────────────────────────────────────────
let token = localStorage.getItem('nc_token');
let currentView = 'dashboard';
let dashPeriod = 'month';

// ── API helper ──────────────────────────────────────────────────────────
async function api(method, path, body) {
  const opts = {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  };
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch('/api' + path, opts);
  if (res.status === 401) { logout(); return null; }
  const ct = res.headers.get('Content-Type') || '';
  if (ct.includes('application/json')) return res.json();
  return res;
}

// ── Auth ────────────────────────────────────────────────────────────────
document.getElementById('login-form').addEventListener('submit', async e => {
  e.preventDefault();
  const err = document.getElementById('login-error');
  err.classList.add('hidden');
  const data = await api('POST', '/auth/login', {
    username: document.getElementById('login-username').value,
    password: document.getElementById('login-password').value,
  });
  if (!data || data.msg) {
    err.textContent = (data && data.msg) || 'Login failed';
    err.classList.remove('hidden');
    return;
  }
  token = data.access_token;
  localStorage.setItem('nc_token', token);
  document.getElementById('nav-username').textContent = data.username;
  showApp();
});

document.getElementById('logout-btn').addEventListener('click', logout);

function logout() {
  token = null;
  localStorage.removeItem('nc_token');
  document.getElementById('login-screen').classList.remove('hidden');
  document.getElementById('main-screen').classList.add('hidden');
}

function showApp() {
  document.getElementById('login-screen').classList.add('hidden');
  document.getElementById('main-screen').classList.remove('hidden');
  navigateTo('dashboard');
}

// ── Navigation ──────────────────────────────────────────────────────────
document.querySelectorAll('#sidebar li[data-view]').forEach(li => {
  li.addEventListener('click', () => navigateTo(li.dataset.view));
});

function navigateTo(view) {
  currentView = view;
  document.querySelectorAll('#sidebar li[data-view]').forEach(li =>
    li.classList.toggle('active', li.dataset.view === view)
  );
  document.querySelectorAll('.view').forEach(v =>
    v.classList.toggle('hidden', v.id !== `view-${view}`)
  );
  const loaders = {
    dashboard: loadDashboard,
    events: loadEvents,
    registers: loadRegisters,
    'fixed-costs': loadFixedCosts,
    partners: loadPartners,
    vendors: loadVendors,
    reports: initReports,
  };
  if (loaders[view]) loaders[view]();
}

// ── Dashboard ───────────────────────────────────────────────────────────
document.querySelectorAll('.period-tabs .tab').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.period-tabs .tab').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    dashPeriod = btn.dataset.period;
    loadDashboard();
  });
});

async function loadDashboard() {
  const data = await api('GET', `/dashboard/?period=${dashPeriod}`);
  if (!data) return;

  const fmt = n => `€${(+n).toLocaleString('en', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const chg = pct => pct === null ? '' : `<span class="change ${pct >= 0 ? 'up' : 'down'}">${pct >= 0 ? '▲' : '▼'} ${Math.abs(pct)}%</span>`;

  document.getElementById('kpi-grid').innerHTML = `
    <div class="kpi-card kpi-revenue">
      <div class="label">Revenue</div>
      <div class="value">${fmt(data.revenue)}</div>
      <div>${chg(data.revenue_change_pct)}</div>
    </div>
    <div class="kpi-card kpi-expense">
      <div class="label">Expenses</div>
      <div class="value">${fmt(data.expenses)}</div>
      <div>${chg(data.expenses_change_pct)}</div>
    </div>
    <div class="kpi-card kpi-net">
      <div class="label">Net Income</div>
      <div class="value">${fmt(data.net_income)}</div>
      <div>${chg(data.net_change_pct)}</div>
    </div>
    <div class="kpi-card">
      <div class="label">Upcoming Events</div>
      <div class="value">${data.upcoming_events}</div>
    </div>
    <div class="kpi-card">
      <div class="label">Overdue Invoices</div>
      <div class="value" style="color:var(--red)">${data.overdue_invoices.count}</div>
      <div style="font-size:0.85rem;color:var(--text-muted)">${fmt(data.overdue_invoices.total)}</div>
    </div>
  `;

  const tbody = document.querySelector('#recent-tx-table tbody');
  tbody.innerHTML = data.recent_transactions.map(t => `
    <tr>
      <td>${t.date}</td>
      <td><span class="badge badge-${t.type}">${t.type}</span></td>
      <td>${t.category || '-'}</td>
      <td style="color:${t.type === 'revenue' ? 'var(--green)' : 'var(--red)'}">${fmt(t.amount)}</td>
      <td>${t.event_name || '-'}</td>
      <td>${t.description || '-'}</td>
    </tr>
  `).join('');
}

// ── Events ──────────────────────────────────────────────────────────────
async function loadEvents() {
  const data = await api('GET', '/events/');
  if (!data) return;
  const fmt = n => `€${(+n).toLocaleString('en', { minimumFractionDigits: 2 })}`;
  document.querySelector('#events-table tbody').innerHTML = data.map(e => `
    <tr>
      <td>${e.name}</td>
      <td>${e.date}</td>
      <td>${e.venue || '-'}</td>
      <td><span class="badge badge-${e.status}">${e.status}</span></td>
      <td style="color:var(--green)">${fmt(0)}</td>
      <td style="color:var(--red)">${fmt(0)}</td>
      <td>${fmt(0)}</td>
      <td>
        <button class="btn-sm" onclick="editEvent(${e.id})">Edit</button>
        <button class="btn-danger" onclick="deleteEvent(${e.id})">Del</button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="8" style="text-align:center;color:var(--text-muted)">No events yet</td></tr>';
}

function showEventModal(event = null) {
  document.getElementById('modal-content').innerHTML = `
    <h3>${event ? 'Edit Event' : 'New Event'}</h3>
    <div class="form-group"><label>Name *</label><input id="m-name" value="${event?.name || ''}"/></div>
    <div class="form-group"><label>Date *</label><input type="date" id="m-date" value="${event?.date || ''}"/></div>
    <div class="form-group"><label>Venue</label><input id="m-venue" value="${event?.venue || ''}"/></div>
    <div class="form-group"><label>Capacity</label><input type="number" id="m-cap" value="${event?.capacity || ''}"/></div>
    <div class="form-group"><label>Status</label>
      <select id="m-status">
        ${['upcoming','ongoing','completed','cancelled'].map(s => `<option ${event?.status===s?'selected':''}>${s}</option>`).join('')}
      </select>
    </div>
    <div class="form-group"><label>Notes</label><textarea id="m-notes">${event?.notes || ''}</textarea></div>
    <div class="modal-actions">
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn-primary" onclick="saveEvent(${event?.id || 'null'})">Save</button>
    </div>
  `;
  openModal();
}

async function saveEvent(id) {
  const body = {
    name: document.getElementById('m-name').value,
    date: document.getElementById('m-date').value,
    venue: document.getElementById('m-venue').value,
    capacity: document.getElementById('m-cap').value || null,
    status: document.getElementById('m-status').value,
    notes: document.getElementById('m-notes').value,
  };
  await api(id ? 'PUT' : 'POST', id ? `/events/${id}` : '/events/', body);
  closeModal(); loadEvents();
}

async function editEvent(id) {
  const e = await api('GET', `/events/${id}`);
  if (e) showEventModal(e);
}

async function deleteEvent(id) {
  if (!confirm('Delete this event?')) return;
  await api('DELETE', `/events/${id}`);
  loadEvents();
}

// ── Registers ───────────────────────────────────────────────────────────
async function loadRegisters() {
  const type = document.getElementById('tx-type-filter').value;
  const data = await api('GET', `/registers/?limit=200${type ? `&type=${type}` : ''}`);
  if (!data) return;
  const fmt = n => `€${(+n).toLocaleString('en', { minimumFractionDigits: 2 })}`;
  document.querySelector('#registers-table tbody').innerHTML = data.items.map(t => `
    <tr>
      <td>${t.date}</td>
      <td><span class="badge badge-${t.type}">${t.type}</span></td>
      <td>${t.category || '-'}</td>
      <td style="color:${t.type === 'revenue' ? 'var(--green)' : 'var(--red)'}">${fmt(t.amount)}</td>
      <td>${t.event_name || '-'}</td>
      <td>${t.description || '-'}</td>
      <td>
        <button class="btn-danger" onclick="deleteTransaction(${t.id})">Del</button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="7" style="text-align:center;color:var(--text-muted)">No transactions yet</td></tr>';
}

document.getElementById('tx-type-filter').addEventListener('change', () => {
  if (currentView === 'registers') loadRegisters();
});

function showTransactionModal() {
  document.getElementById('modal-content').innerHTML = `
    <h3>New Transaction</h3>
    <div class="form-group"><label>Type *</label>
      <select id="m-type"><option value="revenue">Revenue</option><option value="expense">Expense</option></select>
    </div>
    <div class="form-group"><label>Amount *</label><input type="number" step="0.01" id="m-amount"/></div>
    <div class="form-group"><label>Date *</label><input type="date" id="m-date" value="${new Date().toISOString().slice(0,10)}"/></div>
    <div class="form-group"><label>Category</label><input id="m-category"/></div>
    <div class="form-group"><label>Description</label><input id="m-desc"/></div>
    <div class="modal-actions">
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn-primary" onclick="saveTransaction()">Save</button>
    </div>
  `;
  openModal();
}

async function saveTransaction() {
  const body = {
    type: document.getElementById('m-type').value,
    amount: parseFloat(document.getElementById('m-amount').value),
    date: document.getElementById('m-date').value,
    category: document.getElementById('m-category').value,
    description: document.getElementById('m-desc').value,
  };
  await api('POST', '/registers/', body);
  closeModal(); loadRegisters();
}

async function deleteTransaction(id) {
  if (!confirm('Delete this transaction?')) return;
  await api('DELETE', `/registers/${id}`);
  loadRegisters();
}

// ── Fixed Costs ─────────────────────────────────────────────────────────
async function loadFixedCosts() {
  const data = await api('GET', '/fixed-costs/');
  if (!data) return;
  const fmt = n => `€${(+n).toLocaleString('en', { minimumFractionDigits: 2 })}`;
  document.getElementById('fixed-costs-total').textContent = `Monthly Total: ${fmt(data.total)}`;
  document.querySelector('#fixed-costs-table tbody').innerHTML = data.items.map(c => `
    <tr>
      <td>${c.name}</td>
      <td>${c.category || '-'}</td>
      <td>${fmt(c.amount)}</td>
      <td>${c.operational_days}</td>
      <td>${fmt(c.amount / c.operational_days)}</td>
      <td>
        <button class="btn-danger" onclick="deleteFixedCost(${c.id})">Del</button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="6" style="text-align:center;color:var(--text-muted)">No fixed costs yet</td></tr>';
}

function showFixedCostModal() {
  document.getElementById('modal-content').innerHTML = `
    <h3>Add Fixed Cost</h3>
    <div class="form-group"><label>Name *</label><input id="m-name"/></div>
    <div class="form-group"><label>Monthly Amount *</label><input type="number" step="0.01" id="m-amount"/></div>
    <div class="form-group"><label>Category</label><input id="m-cat"/></div>
    <div class="form-group"><label>Operational Days</label><input type="number" id="m-days" value="30"/></div>
    <div class="modal-actions">
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn-primary" onclick="saveFixedCost()">Save</button>
    </div>
  `;
  openModal();
}

async function saveFixedCost() {
  await api('POST', '/fixed-costs/', {
    name: document.getElementById('m-name').value,
    amount: parseFloat(document.getElementById('m-amount').value),
    category: document.getElementById('m-cat').value,
    operational_days: parseInt(document.getElementById('m-days').value) || 30,
  });
  closeModal(); loadFixedCosts();
}

async function deleteFixedCost(id) {
  if (!confirm('Delete this cost?')) return;
  await api('DELETE', `/fixed-costs/${id}`);
  loadFixedCosts();
}

// ── Partners ────────────────────────────────────────────────────────────
async function loadPartners() {
  const data = await api('GET', '/partners/');
  if (!data) return;
  document.querySelector('#partners-table tbody').innerHTML = data.map(p => `
    <tr>
      <td>${p.name}</td>
      <td><span class="badge badge-${p.type === 'artist' ? 'upcoming' : 'settled'}">${p.type}</span></td>
      <td>${p.share_percentage ? p.share_percentage + '%' : '-'}</td>
      <td>${p.contact || '-'}</td>
      <td>
        <button class="btn-danger" onclick="deletePartner(${p.id})">Del</button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="5" style="text-align:center;color:var(--text-muted)">No partners yet</td></tr>';
}

function showPartnerModal() {
  document.getElementById('modal-content').innerHTML = `
    <h3>Add Partner / Artist</h3>
    <div class="form-group"><label>Name *</label><input id="m-name"/></div>
    <div class="form-group"><label>Type</label>
      <select id="m-type"><option value="partner">Partner</option><option value="artist">Artist</option></select>
    </div>
    <div class="form-group"><label>Share %</label><input type="number" step="0.1" id="m-share"/></div>
    <div class="form-group"><label>Contact</label><input id="m-contact"/></div>
    <div class="form-group"><label>Notes</label><textarea id="m-notes"></textarea></div>
    <div class="modal-actions">
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn-primary" onclick="savePartner()">Save</button>
    </div>
  `;
  openModal();
}

async function savePartner() {
  await api('POST', '/partners/', {
    name: document.getElementById('m-name').value,
    type: document.getElementById('m-type').value,
    share_percentage: parseFloat(document.getElementById('m-share').value) || 0,
    contact: document.getElementById('m-contact').value,
    notes: document.getElementById('m-notes').value,
  });
  closeModal(); loadPartners();
}

async function deletePartner(id) {
  if (!confirm('Delete this partner?')) return;
  await api('DELETE', `/partners/${id}`);
  loadPartners();
}

// ── Vendors ─────────────────────────────────────────────────────────────
async function loadVendors() {
  const [vendors, overdue] = await Promise.all([
    api('GET', '/vendors/'),
    api('GET', '/vendors/invoices?status=overdue'),
  ]);
  if (!vendors) return;
  const fmt = n => `€${(+n).toLocaleString('en', { minimumFractionDigits: 2 })}`;

  if (overdue && overdue.length > 0) {
    document.getElementById('overdue-banner').innerHTML = `
      <div class="overdue-alert">⚠ ${overdue.length} overdue invoice(s) — Total: ${fmt(overdue.reduce((s, i) => s + i.amount, 0))}</div>`;
  } else {
    document.getElementById('overdue-banner').innerHTML = '';
  }

  document.querySelector('#vendors-table tbody').innerHTML = vendors.map(v => `
    <tr>
      <td>${v.name}</td>
      <td>${v.contact || '-'}</td>
      <td>${v.payment_terms} days</td>
      <td>-</td>
      <td>-</td>
      <td>
        <button class="btn-sm" onclick="showInvoiceModal(${v.id}, '${v.name}')">Invoice</button>
        <button class="btn-danger" onclick="deleteVendor(${v.id})">Del</button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="6" style="text-align:center;color:var(--text-muted)">No vendors yet</td></tr>';
}

function showVendorModal() {
  document.getElementById('modal-content').innerHTML = `
    <h3>Add Vendor</h3>
    <div class="form-group"><label>Name *</label><input id="m-name"/></div>
    <div class="form-group"><label>Contact</label><input id="m-contact"/></div>
    <div class="form-group"><label>Payment Terms (days)</label><input type="number" id="m-terms" value="30"/></div>
    <div class="form-group"><label>Notes</label><textarea id="m-notes"></textarea></div>
    <div class="modal-actions">
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn-primary" onclick="saveVendor()">Save</button>
    </div>
  `;
  openModal();
}

async function saveVendor() {
  await api('POST', '/vendors/', {
    name: document.getElementById('m-name').value,
    contact: document.getElementById('m-contact').value,
    payment_terms: parseInt(document.getElementById('m-terms').value) || 30,
    notes: document.getElementById('m-notes').value,
  });
  closeModal(); loadVendors();
}

async function deleteVendor(id) {
  if (!confirm('Delete this vendor?')) return;
  await api('DELETE', `/vendors/${id}`);
  loadVendors();
}

function showInvoiceModal(vid, vendorName) {
  document.getElementById('modal-content').innerHTML = `
    <h3>Add Invoice — ${vendorName}</h3>
    <div class="form-group"><label>Amount *</label><input type="number" step="0.01" id="m-amount"/></div>
    <div class="form-group"><label>Due Date *</label><input type="date" id="m-due"/></div>
    <div class="form-group"><label>Description</label><input id="m-desc"/></div>
    <div class="modal-actions">
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn-primary" onclick="saveInvoice(${vid})">Save</button>
    </div>
  `;
  openModal();
}

async function saveInvoice(vid) {
  await api('POST', `/vendors/${vid}/invoices`, {
    amount: parseFloat(document.getElementById('m-amount').value),
    due_date: document.getElementById('m-due').value,
    description: document.getElementById('m-desc').value,
  });
  closeModal(); loadVendors();
}

// ── Reports ─────────────────────────────────────────────────────────────
function initReports() {
  const today = new Date().toISOString().slice(0, 10);
  const firstOfMonth = today.slice(0, 8) + '01';
  document.getElementById('report-start').value = firstOfMonth;
  document.getElementById('report-end').value = today;
}

async function loadReport() {
  const start = document.getElementById('report-start').value;
  const end = document.getElementById('report-end').value;
  const data = await api('GET', `/reports/summary?start=${start}&end=${end}`);
  if (!data) return;
  const fmt = n => `€${(+n).toLocaleString('en', { minimumFractionDigits: 2 })}`;
  document.getElementById('report-summary').innerHTML = `
    <div class="summary-cards">
      <div class="summary-card"><div class="s-label">Revenue</div><div class="s-value" style="color:var(--green)">${fmt(data.revenue)}</div></div>
      <div class="summary-card"><div class="s-label">Expenses</div><div class="s-value" style="color:var(--red)">${fmt(data.expenses)}</div></div>
      <div class="summary-card"><div class="s-label">Net Income</div><div class="s-value" style="color:var(--accent)">${fmt(data.net_income)}</div></div>
    </div>
    <h3 style="margin-bottom:0.75rem">Events in Period</h3>
    <table>
      <thead><tr><th>Event</th><th>Date</th><th>Revenue</th><th>Expenses</th><th>Net</th></tr></thead>
      <tbody>
        ${data.events.map(e => `
          <tr>
            <td>${e.name}</td><td>${e.date}</td>
            <td style="color:var(--green)">${fmt(e.revenue)}</td>
            <td style="color:var(--red)">${fmt(e.expenses)}</td>
            <td>${fmt(e.revenue - e.expenses)}</td>
          </tr>`).join('') || '<tr><td colspan="5" style="text-align:center;color:var(--text-muted)">No events</td></tr>'}
      </tbody>
    </table>
  `;
}

function exportCSV() {
  const start = document.getElementById('report-start').value;
  const end = document.getElementById('report-end').value;
  window.location.href = `/api/reports/export/csv?start=${start}&end=${end}`;
}

function exportPDF() {
  const start = document.getElementById('report-start').value;
  const end = document.getElementById('report-end').value;
  window.location.href = `/api/reports/export/pdf?start=${start}&end=${end}`;
}

// ── Modal ────────────────────────────────────────────────────────────────
function openModal() { document.getElementById('modal-overlay').classList.remove('hidden'); }
function closeModal() { document.getElementById('modal-overlay').classList.add('hidden'); }
document.getElementById('modal-overlay').addEventListener('click', e => {
  if (e.target === document.getElementById('modal-overlay')) closeModal();
});

// ── Init ─────────────────────────────────────────────────────────────────
if (token) {
  api('GET', '/auth/me').then(me => {
    if (me && me.username) {
      document.getElementById('nav-username').textContent = me.username;
      showApp();
    }
  });
}
