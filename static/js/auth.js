/**
 * PassProof – Auth JS
 * Handles login, logout, password change, session management.
 */
const API = '';

// ── Toast System ────────────────────────────────────────
function showToast(msg, type = 'info') {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'toast-container';
    document.body.appendChild(container);
  }
  const t = document.createElement('div');
  t.className = `toast toast-${type}`;
  const icons = { success: '✓', error: '✕', warning: '⚠', info: 'ℹ' };
  t.innerHTML = `<span>${icons[type] || 'ℹ'}</span><span>${msg}</span>`;
  container.appendChild(t);
  setTimeout(() => t.remove(), 4000);
}

// ── API Helper ──────────────────────────────────────────
async function apiFetch(url, options = {}) {
  const token = localStorage.getItem('pp_token');
  const headers = { ...(options.headers || {}) };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  try {
    const res = await fetch(API + url, { ...options, headers });
    if (res.status === 401) {
      localStorage.clear();
      showToast('Session expired. Please login again.', 'warning');
      setTimeout(() => window.location.href = '/login', 1500);
      return null;
    }
    const data = await res.json();
    if (!res.ok) {
      showToast(data.msg || 'Something went wrong', 'error');
      return null;
    }
    return data;
  } catch (e) {
    showToast('Network error', 'error');
    return null;
  }
}

// ── Session Check ───────────────────────────────────────
function checkSession() {
  const token = localStorage.getItem('pp_token');
  if (!token) return false;
  try {
    const payload = JSON.parse(atob(token.split('.')[1]));
    const exp = payload.exp * 1000;
    const now = Date.now();
    if (now >= exp) {
      localStorage.clear();
      window.location.href = '/login';
      return false;
    }
    // 15 min warning
    const warn = exp - 15 * 60 * 1000;
    if (now >= warn) {
      const banner = document.getElementById('session-warning');
      if (banner) banner.classList.add('show');
    }
    return true;
  } catch {
    return true;
  }
}

function getRole() { return localStorage.getItem('pp_role'); }
function getUserName() { return localStorage.getItem('pp_name') || 'User'; }
function getUserId() { return localStorage.getItem('pp_user_id') || ''; }

function logout() {
  apiFetch('/api/auth/logout', { method: 'POST' }).finally(() => {
    localStorage.clear();
    window.location.href = '/login';
  });
}

function requireAuth(role) {
  if (!checkSession()) {
    window.location.href = '/login';
    return false;
  }
  if (role && getRole() !== role) {
    window.location.href = '/login';
    return false;
  }
  return true;
}

// ── Redirect map ────────────────────────────────────────
const DASHBOARDS = {
  admin: '/admin/dashboard',
  hod: '/hod/dashboard',
  dept_head: '/dept-head/dashboard',
  event_head: '/event-head/dashboard',
  faculty: '/faculty/dashboard',
  student: '/student/dashboard',
};

// ── Login Page Logic ────────────────────────────────────
function initLoginPage() {
  const pills = document.querySelectorAll('.role-pill');
  const form = document.getElementById('login-form');
  let selectedRole = '';

  pills.forEach(p => {
    p.addEventListener('click', () => {
      pills.forEach(x => x.classList.remove('active'));
      p.classList.add('active');
      selectedRole = p.dataset.role;
    });
  });

  const eyeToggle = document.getElementById('eye-toggle');
  const pwInput = document.getElementById('login-password');
  if (eyeToggle && pwInput) {
    eyeToggle.addEventListener('click', () => {
      const show = pwInput.type === 'password';
      pwInput.type = show ? 'text' : 'password';
      eyeToggle.textContent = show ? '🙈' : '👁';
    });
  }

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!selectedRole) { showToast('Please select a role', 'warning'); return; }
      const email = document.getElementById('login-email').value.trim();
      const password = pwInput.value.trim();
      if (!email || !password) { showToast('Fill all fields', 'warning'); return; }

      const btn = form.querySelector('.btn-login');
      btn.classList.add('loading');
      btn.textContent = 'Signing in...';

      const data = await apiFetch('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password, role: selectedRole }),
      });

      btn.classList.remove('loading');
      btn.textContent = 'Sign In';

      if (data) {
        localStorage.setItem('pp_token', data.token);
        localStorage.setItem('pp_role', data.role);
        localStorage.setItem('pp_name', data.name);
        localStorage.setItem('pp_user_id', data.user_id);
        showToast(`Welcome, ${data.name}!`, 'success');
        setTimeout(() => {
          if (data.is_first_login) {
            window.location.href = '/change-password';
          } else {
            window.location.href = DASHBOARDS[data.role] || '/login';
          }
        }, 800);
      }
    });
  }
}

// ── Change Password Logic ───────────────────────────────
function initChangePasswordPage() {
  const form = document.getElementById('cp-form');
  const newPw = document.getElementById('new-password');
  const strengthBar = document.querySelector('.strength-meter .bar');
  const strengthLabel = document.querySelector('.strength-label');

  if (newPw) {
    newPw.addEventListener('input', () => {
      const v = newPw.value;
      let strength = 0;
      if (v.length >= 6) strength++;
      if (/[A-Z]/.test(v) && /[a-z]/.test(v)) strength++;
      if (/[0-9]/.test(v) || /[^A-Za-z0-9]/.test(v)) strength++;
      if (strengthBar) {
        strengthBar.className = 'bar ' + ['', 'weak', 'medium', 'strong'][strength];
      }
      if (strengthLabel) {
        strengthLabel.className = 'strength-label ' + ['', 'weak', 'medium', 'strong'][strength];
        strengthLabel.textContent = ['', 'Weak', 'Medium', 'Strong'][strength];
      }
    });
  }

  document.querySelectorAll('.eye-toggle-cp').forEach(btn => {
    btn.addEventListener('click', () => {
      const input = btn.parentElement.querySelector('input');
      const show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      btn.textContent = show ? '🙈' : '👁';
    });
  });

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const currentPw = document.getElementById('current-password').value;
      const newPwVal = newPw.value;
      const confirmPw = document.getElementById('confirm-password').value;

      if (!currentPw || !newPwVal || !confirmPw) {
        showToast('Fill all fields', 'warning'); return;
      }
      if (newPwVal !== confirmPw) {
        showToast('Passwords do not match', 'error'); return;
      }
      if (newPwVal.length < 6) {
        showToast('Min 6 characters', 'warning'); return;
      }

      const data = await apiFetch('/api/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: currentPw, new_password: newPwVal }),
      });

      if (data) {
        showToast('Password changed!', 'success');
        setTimeout(() => {
          const role = data.role || getRole();
          window.location.href = DASHBOARDS[role] || '/login';
        }, 1000);
      }
    });
  }
}

// ── Notification Bell ───────────────────────────────────
async function loadNotifications() {
  const data = await apiFetch('/api/notifications');
  if (!data) return;
  const badge = document.querySelector('.notif-badge');
  const list = document.querySelector('.notif-list');
  if (!badge || !list) return;

  const notifs = data.notifications || [];
  if (notifs.length > 0) {
    badge.textContent = notifs.length;
    badge.classList.remove('hidden');
  } else {
    badge.classList.add('hidden');
  }

  list.innerHTML = notifs.length ? notifs.map(n => `
    <div class="notif-item ${n.is_read ? '' : 'unread'}" onclick="window.location.href='${n.action_url || '#'}'">
      <div class="notif-dot ${n.notification_type || 'info'}"></div>
      <div>
        <div class="notif-text">${n.message}</div>
        <div class="notif-time">${timeAgo(n.created_at)}</div>
      </div>
    </div>
  `).join('') : '<div class="empty-state" style="padding:24px"><p>No notifications</p></div>';
}

function toggleNotifDropdown() {
  const dd = document.querySelector('.notif-dropdown');
  if (dd) dd.classList.toggle('show');
}

async function markAllRead() {
  await apiFetch('/api/notifications/mark-read', { method: 'POST' });
  const badge = document.querySelector('.notif-badge');
  if (badge) badge.classList.add('hidden');
  document.querySelectorAll('.notif-item.unread').forEach(el => el.classList.remove('unread'));
  showToast('All marked as read', 'success');
}

function timeAgo(isoStr) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  const diff = Math.floor((Date.now() - d.getTime()) / 1000);
  if (diff < 60) return 'just now';
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

// ── Mobile sidebar toggle ───────────────────────────────
function toggleSidebar() {
  document.querySelector('.sidebar')?.classList.toggle('open');
  document.querySelector('.sidebar-overlay')?.classList.toggle('show');
}

// ── Academic Year Helper ────────────────────────────────
function getCurrentAY() {
  const now = new Date();
  const y = now.getMonth() >= 5 ? now.getFullYear() : now.getFullYear() - 1;
  return `${y}-${String(y + 1).slice(2)}`;
}

// ── Init session check interval ─────────────────────────
if (localStorage.getItem('pp_token')) {
  setInterval(checkSession, 60000);
}
