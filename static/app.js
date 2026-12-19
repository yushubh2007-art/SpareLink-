
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];

let token = localStorage.getItem('sparelink_token');
let user = JSON.parse(localStorage.getItem('sparelink_user') || 'null');
let partsCache = [];
let currentEmergencyId = null;

const headers = () => ({
  'Content-Type': 'application/json',
  'Authorization': `Bearer ${token}`
});

async function api(path, opts = {}) {
  const r = await fetch('/api' + path, {
    ...opts,
    headers: { ...headers(), ...(opts.headers || {}) }
  });

  let d = {};
  try {
    d = await r.json();
  } catch {}

  if (!r.ok) throw new Error(d.detail || 'Something went wrong');
  return d;
}

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2600);
}

function setSession(data) {
  token = data.token;
  user = data.user;
  localStorage.setItem('sparelink_token', token);
  localStorage.setItem('sparelink_user', JSON.stringify(user));
  showApp();
}

function showAuth() {
  $('#auth').classList.remove('hidden');
  $('#app').classList.add('hidden');
}

async function showApp() {
  $('#auth').classList.add('hidden');
  $('#app').classList.remove('hidden');

  $('#sideName').textContent = user.name;
  $('#sideOrg').textContent = user.organization;
  $('#avatar').textContent = user.name[0].toUpperCase();
  $('#topUser').textContent = user.name;
  $('#welcomeName').textContent = user.name.split(' ')[0];

  $('#emergencyCity').value = user.city || '';

  await refreshStats();
  navigate('overview');
}

function formObj(form) {
  return Object.fromEntries(new FormData(form).entries());
}

// ==============================
// AUTHENTICATION
// ==============================

$$('.tab').forEach(b => {
  b.onclick = () => {
    $$('.tab').forEach(x => x.classList.toggle('active', x === b));
    $('#loginForm').classList.toggle('hidden', b.dataset.tab !== 'login');
    $('#registerForm').classList.toggle('hidden', b.dataset.tab !== 'register');
    $('#authError').textContent = '';
  };
});

$('#loginForm').onsubmit = async e => {
  e.preventDefault();

  try {
    setSession(await api('/login', {
      method: 'POST',
      body: JSON.stringify(formObj(e.target))
    }));
  } catch (err) {
    $('#authError').textContent = err.message;
  }
};

$('#registerForm').onsubmit = async e => {
  e.preventDefault();

  try {
    setSession(await api('/register', {
      method: 'POST',
      body: JSON.stringify(formObj(e.target))
    }));
    toast('Welcome to SpareLink!');
  } catch (err) {
    $('#authError').textContent = err.message;
  }
};

// ==============================
// NAVIGATION
// ==============================

function navigate(page) {
  $$('.page').forEach(p => p.classList.add('hidden'));

  const target = $('#page-' + page);
  if (!target) return;

  target.classList.remove('hidden');

  $$('.nav').forEach(n => {
    n.classList.toggle('active', n.dataset.page === page);
  });

  const titles = {
    overview: 'Overview',
    discover: 'Find spare parts',
    inventory: 'My inventory',
    requests: 'Requests',
    emergency: 'Emergency Spare Part Finder'
  };

  $('#pageTitle').textContent = titles[page] || 'SpareLink';

  if (page === 'discover') loadParts();
  if (page === 'inventory') loadMyParts();
  if (page === 'requests') loadRequests();
}

$$('.nav').forEach(b => {
  b.onclick = () => navigate(b.dataset.page);
});

$$('[data-goto]').forEach(b => {
  b.onclick = () => navigate(b.dataset.goto);
});

$('#logout').onclick = () => {
  token = null;
  user = null;
  localStorage.removeItem('sparelink_token');
  localStorage.removeItem('sparelink_user');
  showAuth();
};

// ==============================
// DASHBOARD STATISTICS
// ==============================

async function refreshStats() {
  try {
    const s = await api('/stats');

    $('#statListed').textContent = s.listed_parts;
    $('#statUnits').textContent = s.available_units;
    $('#statIncoming').textContent = s.incoming_requests;
    $('#statOutgoing').textContent = s.my_requests;

  } catch (e) {
    console.error(e);
  }
}

// ==============================
// HTML ESCAPING
// ==============================

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  })[c]);
}

// ==============================
// INVENTORY PART CARDS
// ==============================

function partCard(p, own = false) {
  return `
  <article class="part-card">
    <div class="part-top">
      <div class="part-icon">
        ${{Bearings:'⚙',Sensors:'⌁',Belts:'⟷',Valves:'◉',Motors:'↻',Electrical:'ϟ'}[p.category] || '▦'}
      </div>
      <span class="pill">${p.quantity} in stock</span>
    </div>

    <h4>${esc(p.name)}</h4>

    <div class="part-no">
      ${esc(p.part_number)} · ${esc(p.category)}
    </div>

    <div class="part-meta">
      <div><span>CONDITION</span><b>${esc(p.condition)}</b></div>
      <div><span>LOCATION</span><b>⌖ ${esc(p.city)}</b></div>
      <div><span>SUPPLIER</span><b>${esc(p.organization || user.organization)}</b></div>
      <div><span>SUPPLIER TYPE</span><b>${esc(p.supplier_type || user.role)}</b></div>
    </div>

    <div class="supplier">
      ${esc(p.description || 'No additional description provided.')}
    </div>

    <div class="part-actions">
      <div class="price">
        ₹${Number(p.price).toLocaleString('en-IN')}
        <small>/ unit</small>
      </div>

      ${
        own
        ? '<span class="pill">Your listing</span>'
        : `<button class="primary" onclick="openRequest(${p.id},'${esc(p.name).replace(/'/g, "\\'")}',${p.quantity})">Request part →</button>`
      }
    </div>
  </article>`;
}

// ==============================
// DISCOVER PARTS
// ==============================

async function loadParts() {
  try {
    const q = encodeURIComponent($('#searchInput').value.trim());
    const cat = encodeURIComponent($('#categoryFilter').value);
    const city = encodeURIComponent($('#cityFilter').value.trim());

    partsCache = await api(
      `/parts?q=${q}&category=${cat}&city=${city}`
    );

    $('#partsGrid').innerHTML = partsCache.length
      ? partsCache.map(p => partCard(p, p.owner_id === user.id)).join('')
      : '<div class="empty">No matching parts found. Try another part number or location.</div>';

  } catch (e) {
    toast(e.message);
  }
}

$('#searchBtn').onclick = loadParts;

$('#searchInput').addEventListener('keydown', e => {
  if (e.key === 'Enter') loadParts();
});

// ==============================
// MY INVENTORY
// ==============================

async function loadMyParts() {
  try {
    const all = await api('/parts');
    const mine = all.filter(p => p.owner_id === user.id);

    $('#myParts').innerHTML = mine.length
      ? mine.map(p => partCard(p, true)).join('')
      : '<div class="empty">You have not listed any parts yet. Add your first spare part to the network.</div>';

  } catch (e) {
    toast(e.message);
  }
}

$('#addPartBtn').onclick = () => {
  $('#partForm').reset();
  $('#partModal').classList.remove('hidden');
};

$('#partForm').onsubmit = async e => {
  e.preventDefault();

  const d = formObj(e.target);
  d.quantity = Number(d.quantity);
  d.price = Number(d.price);

  try {
    await api('/parts', {
      method: 'POST',
      body: JSON.stringify(d)
    });

    $('#partModal').classList.add('hidden');
    toast('Spare part listing published');

    await refreshStats();
    loadMyParts();

  } catch (err) {
    $('#partError').textContent = err.message;
  }
};

// ==============================
// NORMAL REQUESTS
// ==============================

window.openRequest = (id, name, max) => {
  $('#requestForm').reset();
  $('#requestForm [name=part_id]').value = id;
  $('#requestForm [name=quantity]').max = max;

  $('#requestPartName').textContent =
    name + ' · Available quantity: ' + max;

  $('#requestModal').classList.remove('hidden');
};

$('#requestForm').onsubmit = async e => {
  e.preventDefault();

  const d = formObj(e.target);
  d.part_id = Number(d.part_id);
  d.quantity = Number(d.quantity);

  try {
    await api('/requests', {
      method: 'POST',
      body: JSON.stringify(d)
    });

    $('#requestModal').classList.add('hidden');
    toast('Request sent to supplier');

    refreshStats();

  } catch (err) {
    $('#requestError').textContent = err.message;
  }
};

// ==============================
// REQUEST LIST
// ==============================

async function loadRequests() {
  try {
    const rs = await api('/requests');

    $('#requestBadge').textContent =
      rs.filter(r => r.status === 'Pending' && r.owner_id === user.id).length || '';

    $('#requestsList').innerHTML = rs.length
      ? rs.map(r => {
          const incoming = r.owner_id === user.id;

          return `
          <article class="request-card">
            <div>
              <h4>
                ${esc(r.part_name)}
                <span class="part-no">(${esc(r.part_number)})</span>
              </h4>

              <p>
                ${incoming
                  ? 'Requested by ' + esc(r.requester_org)
                  : 'Requested from ' + esc(r.supplier_org)}
                · Qty ${r.quantity} · ${r.created_at}
              </p>

              ${r.message ? `<p>“${esc(r.message)}”</p>` : ''}
            </div>

            <div class="request-right">
              <span class="status ${esc(r.status)}">${esc(r.status)}</span>

              ${
                incoming && r.status === 'Pending'
                ? `
                  <button class="primary" onclick="updateRequest(${r.id},'Approved')">Approve</button>
                  <button class="logout" onclick="updateRequest(${r.id},'Rejected')">Reject</button>
                `
                : ''
              }
            </div>
          </article>`;
        }).join('')
      : '<div class="empty">No requests yet. When someone requests a part, it will appear here.</div>';

  } catch (e) {
    toast(e.message);
  }
}

window.updateRequest = async (id, status) => {
  try {
    await api('/requests/' + id, {
      method: 'PATCH',
      body: JSON.stringify({status})
    });

    toast('Request ' + status.toLowerCase());

    loadRequests();
    refreshStats();

  } catch (e) {
    toast(e.message);
  }
};

// ==============================
// EMERGENCY SPARE PART FINDER
// ==============================

$('#emergencyForm').onsubmit = async e => {
  e.preventDefault();

  const d = formObj(e.target);
  d.quantity = Number(d.quantity);

  $('#emergencyError').textContent = '';
  $('#emergencyResults').innerHTML =
    '<p class="muted">Creating emergency request and searching inventory...</p>';

  try {
    // Create emergency request
    const created = await api('/emergency-requests', {
      method: 'POST',
      body: JSON.stringify(d)
    });

    currentEmergencyId = created.id;

    toast('Emergency request created');

    // Search matching suppliers
    await findEmergencyMatches(currentEmergencyId);

    await refreshStats();

  } catch (err) {
    $('#emergencyError').textContent = err.message;
    $('#emergencyResults').innerHTML = '';
  }
};


// ==============================
// FIND MATCHING SUPPLIERS
// ==============================

async function findEmergencyMatches(emergencyId) {
  const box = $('#emergencyResults');

  box.innerHTML =
    '<p class="muted">Searching for matching suppliers...</p>';

  try {
    const data = await api(
      `/emergency-requests/${emergencyId}/matches`
    );

    if (!data.matches.length) {
      box.innerHTML = `
        <div class="empty">
          <h3>No matching supplier found</h3>
          <p>Try another part name or part number, or check again later.</p>
          <p>Your emergency request has been saved.</p>
        </div>
      `;
      return;
    }

    box.innerHTML = `
      <h3>Matching suppliers (${data.total_matches})</h3>
      <p class="muted">
        Exact part number and same-city suppliers receive priority.
      </p>

      ${data.matches.map(p => `
        <article class="match-card">

          <h4>${esc(p.name)}</h4>

          <div class="part-no">
            ${esc(p.part_number)} · ${esc(p.category)}
          </div>

          <div>
            ${
              p.exact_part_number_match
              ? '<span class="match-tag">Exact part number match</span>'
              : '<span class="match-tag blue">Name/category match</span>'
            }

            ${
              p.same_city
              ? '<span class="match-tag">Same city</span>'
              : '<span class="match-tag blue">Different city</span>'
            }
          </div>

          <div class="match-details">
            <span>Supplier: <b>${esc(p.organization)}</b></span>
            <span>Contact: <b>${esc(p.contact_name)}</b></span>
            <span>Location: <b>${esc(p.city)}</b></span>
            <span>Available: <b>${p.quantity}</b></span>
            <span>Price: <b>₹${Number(p.price).toLocaleString('en-IN')}</b></span>
            <span>Condition: <b>${esc(p.condition)}</b></span>
          </div>

          <button
            class="primary emergency-submit"
            onclick="sendEmergencyRequest(${emergencyId},${p.id},this)"
          >
            Send Emergency Request →
          </button>

        </article>
      `).join('')}

      <p class="emergency-note">
        Supplier availability is based on the inventory currently listed on SpareLink.
        Contact the supplier to confirm stock before arranging the part.
      </p>
    `;

  } catch (err) {
    box.innerHTML = `<div class="error">${esc(err.message)}</div>`;
  }
}


// ==============================
// SEND EMERGENCY REQUEST
// ==============================

window.sendEmergencyRequest = async (emergencyId, partId, button) => {

  if (!confirm('Send this emergency request to the selected supplier?')) {
    return;
  }

  button.disabled = true;
  button.textContent = 'Sending...';

  try {
    const result = await api(
      `/emergency-requests/${emergencyId}/send-request/${partId}`,
      {method: 'POST'}
    );

    toast('Emergency request sent successfully!');

    button.textContent = 'Request sent ✓';

    // Refresh the request list and stats
    await refreshStats();

  } catch (err) {
    button.disabled = false;
    button.textContent = 'Send Emergency Request →';
    toast(err.message);
  }
};


// ==============================
// MODAL CONTROLS
// ==============================

$$('[data-close]').forEach(b => {
  b.onclick = () => {
    $('#' + b.dataset.close).classList.add('hidden');
  };
});

$$('.modal').forEach(m => {
  m.onclick = e => {
    if (e.target === m) m.classList.add('hidden');
  };
});


// ==============================
// START APPLICATION
// ==============================

(async () => {
  if (token && user) {
    try {
      user = await api('/me');

      localStorage.setItem(
        'sparelink_user',
        JSON.stringify(user)
      );

      await showApp();

    } catch {
      showAuth();
    }
  } else {
    showAuth();
  }
})();
