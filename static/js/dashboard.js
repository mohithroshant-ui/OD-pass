/**
 * PassProof – Dashboard JS
 * All dashboard logic for every role.
 */

// ══════════════════════════════════════════════════════════
//  ADMIN DASHBOARD
// ══════════════════════════════════════════════════════════
async function initAdminDashboard() {
  if (!requireAuth('admin')) return;
  document.getElementById('user-name').textContent = getUserName();
  await loadAdminStats();
  await loadUsers();
  loadNotifications();
}

async function loadAdminStats() {
  const d = await apiFetch('/api/admin/stats');
  if (!d) return;
  setText('stat-total', d.total_users);
  setText('stat-active', d.active_users);
  setText('stat-students', d.total_students);
  setText('stat-staff', d.total_staff);
}

let adminPage = 1;
async function loadUsers(page = 1) {
  adminPage = page;
  const role = document.getElementById('filter-role')?.value || '';
  const search = document.getElementById('search-users')?.value || '';
  const params = new URLSearchParams({ page, ...(role && { role }), ...(search && { search }) });
  const d = await apiFetch(`/api/admin/users?${params}`);
  if (!d) return;
  const tbody = document.getElementById('users-tbody');
  if (!tbody) return;
  tbody.innerHTML = d.users.map(u => `
    <tr>
      <td><strong>${u.name}</strong></td>
      <td>${u.email || ''}</td>
      <td><span class="badge badge-${u.role}">${u.role.replace('_',' ')}</span></td>
      <td>${u.department || ''}</td>
      <td><span class="badge badge-${u.is_active ? 'active' : 'inactive'}">${u.is_active ? 'Active' : 'Inactive'}</span></td>
      <td>
        <div class="btn-group">
          <button class="btn btn-sm btn-outline" onclick="editUser('${u._id}','${u.name}','${u.email}','${u.department}')">✏️</button>
          <button class="btn btn-sm btn-danger" onclick="deactivateUser('${u._id}')">🗑</button>
          <button class="btn btn-sm btn-warning" onclick="resetPw('${u._id}')">🔑</button>
        </div>
      </td>
    </tr>
  `).join('');
  renderPagination('users-pagination', d.page, d.pages, loadUsers);
}

async function createUser() {
  const fields = ['cu-name','cu-email','cu-password','cu-role','cu-department'];
  const vals = {};
  for (const f of fields) {
    const el = document.getElementById(f);
    if (!el) return;
    vals[f.replace('cu-','')] = el.value.trim();
  }
  vals.staff_id = document.getElementById('cu-staffid')?.value.trim() || '';
  vals.roll_no = document.getElementById('cu-rollno')?.value.trim() || '';
  vals.year = document.getElementById('cu-year')?.value.trim() || '';
  vals.dob = document.getElementById('cu-dob')?.value.trim() || '';
  if (!vals.name || !vals.email || !vals.password || !vals.role || !vals.department) {
    showToast('Fill all required fields', 'warning'); return;
  }
  const d = await apiFetch('/api/admin/users', { method: 'POST', body: JSON.stringify(vals) });
  if (d) { showToast('User created!', 'success'); closeModal('create-user-modal'); loadUsers(); loadAdminStats(); }
}

async function deactivateUser(id) {
  if (!confirm('Deactivate this user?')) return;
  const d = await apiFetch(`/api/admin/users/${id}`, { method: 'DELETE' });
  if (d) { showToast('User deactivated', 'success'); loadUsers(); loadAdminStats(); }
}

async function resetPw(id) {
  if (!confirm('Reset password to default?')) return;
  const d = await apiFetch(`/api/admin/users/${id}/reset-password`, { method: 'POST' });
  if (d) showToast('Password reset', 'success');
}

function editUser(id, name, email, dept) {
  document.getElementById('eu-name').value = name;
  document.getElementById('eu-email').value = email;
  document.getElementById('eu-department').value = dept;
  document.getElementById('edit-user-form').onsubmit = async (e) => {
    e.preventDefault();
    const d = await apiFetch(`/api/admin/users/${id}`, {
      method: 'PUT',
      body: JSON.stringify({
        name: document.getElementById('eu-name').value,
        email: document.getElementById('eu-email').value,
        department: document.getElementById('eu-department').value,
      })
    });
    if (d) { showToast('Updated', 'success'); closeModal('edit-user-modal'); loadUsers(); }
  };
  openModal('edit-user-modal');
}

async function bulkUpload() {
  const fileInput = document.getElementById('bulk-file');
  const type = document.getElementById('bulk-type')?.value || 'student';
  if (!fileInput?.files[0]) { showToast('Select a file', 'warning'); return; }
  const fd = new FormData();
  fd.append('file', fileInput.files[0]);
  fd.append('type', type);
  const d = await apiFetch('/api/admin/users/bulk-upload', { method: 'POST', body: fd, headers: {} });
  if (d) {
    showToast(`Uploaded ${d.success_count} ${type}(s)`, 'success');
    if (d.errors?.length) {
      document.getElementById('bulk-errors').innerHTML =
        d.errors.map(e => `<div style="color:var(--error);font-size:0.8rem;">• ${e}</div>`).join('');
    }
    loadUsers(); loadAdminStats();
  }
}

// ══════════════════════════════════════════════════════════
//  DEPT HEAD DASHBOARD
// ══════════════════════════════════════════════════════════
async function initDeptHeadDashboard() {
  if (!requireAuth('dept_head')) return;
  document.getElementById('user-name').textContent = getUserName();
  await loadDeptStats();
  await loadDeptPending();
  loadNotifications();
}

async function loadDeptStats() {
  const d = await apiFetch('/api/dept-head/stats');
  if (!d) return;
  setText('stat-pending', d.pending);
  setText('stat-approved', d.approved);
  setText('stat-rejected', d.rejected);
  setText('stat-total', d.total);
}

async function loadDeptPending() {
  const d = await apiFetch('/api/dept-head/pending');
  if (!d) return;
  renderODTable('pending-tbody', d.records, 'dept_head');
}

async function loadDeptApproved() {
  const d = await apiFetch('/api/dept-head/approved');
  if (!d) return;
  renderODTable('approved-tbody', d.records, 'dept_head_view');
}

async function loadDeptRejected() {
  const d = await apiFetch('/api/dept-head/rejected');
  if (!d) return;
  renderODTable('rejected-tbody', d.records, 'dept_head_view');
}

async function deptApprove(id) {
  const d = await apiFetch(`/api/dept-head/approve/${id}`, { method: 'POST' });
  if (d) { showToast('Approved!', 'success'); loadDeptPending(); loadDeptStats(); }
}

async function deptBulkApprove() {
  const checked = document.querySelectorAll('.od-check:checked');
  const ids = Array.from(checked).map(c => c.dataset.id);
  if (!ids.length) { showToast('Select records', 'warning'); return; }
  const d = await apiFetch('/api/dept-head/approve/bulk', { method: 'POST', body: JSON.stringify({ ids }) });
  if (d) { showToast(d.msg, 'success'); loadDeptPending(); loadDeptStats(); }
}

function deptReject(id) {
  document.getElementById('reject-form').onsubmit = async (e) => {
    e.preventDefault();
    const reason = document.getElementById('reject-reason').value.trim();
    if (!reason) { showToast('Enter reason', 'warning'); return; }
    const d = await apiFetch(`/api/dept-head/reject/${id}`, { method: 'POST', body: JSON.stringify({ reason }) });
    if (d) { showToast('Rejected', 'success'); closeModal('reject-modal'); loadDeptPending(); loadDeptStats(); }
  };
  document.getElementById('reject-reason').value = '';
  openModal('reject-modal');
}

// ══════════════════════════════════════════════════════════
//  HOD DASHBOARD
// ══════════════════════════════════════════════════════════
async function initHodDashboard() {
  if (!requireAuth('hod')) return;
  document.getElementById('user-name').textContent = getUserName();
  await loadHodStats();
  await loadHodPending();
  loadNotifications();
}

async function loadHodStats() {
  const d = await apiFetch('/api/hod/stats');
  if (!d) return;
  setText('stat-pending', d.pending);
  setText('stat-approved-today', d.approved_today);
  setText('stat-month', d.total_month);
  setText('stat-depts', d.departments);
}

async function loadHodPending() {
  const d = await apiFetch('/api/hod/pending');
  if (!d) return;
  // Check conflicts
  const conflicts = d.records.filter(r => r.has_conflict);
  const alertBox = document.getElementById('conflict-alerts');
  if (alertBox) {
    alertBox.innerHTML = conflicts.map(c => `
      <div class="conflict-alert">
        <span class="alert-icon">⚠️</span>
        <span class="alert-text">Conflict: ${c.student_name} (${c.roll_no}) has multiple OD on ${c.od_date}</span>
      </div>
    `).join('');
  }
  renderODTable('hod-pending-tbody', d.records, 'hod');
}

async function hodApprove(id) {
  const d = await apiFetch(`/api/hod/approve/${id}`, { method: 'POST' });
  if (d) { showToast(`Approved! Pass: ${d.pass_id}`, 'success'); loadHodPending(); loadHodStats(); }
}

async function hodBulkApprove() {
  const checked = document.querySelectorAll('.od-check:checked');
  const ids = Array.from(checked).map(c => c.dataset.id);
  if (!ids.length) { showToast('Select records', 'warning'); return; }
  const d = await apiFetch('/api/hod/approve/bulk', { method: 'POST', body: JSON.stringify({ ids }) });
  if (d) { showToast(d.msg, 'success'); loadHodPending(); loadHodStats(); }
}

function hodReject(id) {
  document.getElementById('reject-form').onsubmit = async (e) => {
    e.preventDefault();
    const reason = document.getElementById('reject-reason').value.trim();
    if (!reason) { showToast('Enter reason', 'warning'); return; }
    const d = await apiFetch(`/api/hod/reject/${id}`, { method: 'POST', body: JSON.stringify({ reason }) });
    if (d) { showToast('Rejected', 'success'); closeModal('reject-modal'); loadHodPending(); loadHodStats(); }
  };
  document.getElementById('reject-reason').value = '';
  openModal('reject-modal');
}

async function uploadLetter(id) {
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = '.pdf';
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    const d = await apiFetch(`/api/hod/upload-letter/${id}`, { method: 'POST', body: fd, headers: {} });
    if (d) showToast('Letter uploaded', 'success');
  };
  input.click();
}

// ══════════════════════════════════════════════════════════
//  HOD ANALYTICS
// ══════════════════════════════════════════════════════════
async function initHodAnalytics() {
  if (!requireAuth('hod')) return;
  document.getElementById('user-name').textContent = getUserName();
  const d = await apiFetch('/api/hod/analytics');
  if (!d) return;
  initCharts(d.department_data, d.event_vs_individual, d.monthly_trend);
  // Top students table
  const tbody = document.getElementById('top-students-tbody');
  if (tbody && d.top_students) {
    tbody.innerHTML = d.top_students.map((s, i) => `
      <tr>
        <td><strong>${i + 1}</strong></td>
        <td>${s.name}</td>
        <td>${s.roll_no}</td>
        <td>${s.department}</td>
        <td><strong>${s.count}</strong></td>
      </tr>
    `).join('');
  }
  loadNotifications();
}

// ══════════════════════════════════════════════════════════
//  HOD AUDIT LOG
// ══════════════════════════════════════════════════════════
async function initHodAuditLog() {
  if (!requireAuth('hod')) return;
  document.getElementById('user-name').textContent = getUserName();
  await loadAuditLogs();
  loadNotifications();
}

async function loadAuditLogs(page = 1) {
  const role = document.getElementById('filter-audit-role')?.value || '';
  const action = document.getElementById('filter-audit-action')?.value || '';
  const params = new URLSearchParams({ page, ...(role && { role }), ...(action && { action }) });
  const d = await apiFetch(`/api/hod/audit-logs?${params}`);
  if (!d) return;
  const feed = document.getElementById('audit-feed');
  if (!feed) return;
  feed.innerHTML = d.logs.map(l => {
    let cls = 'create';
    if (l.action.includes('approve')) cls = 'approve';
    else if (l.action.includes('reject')) cls = 'reject';
    else if (l.action.includes('edit') || l.action.includes('update')) cls = 'edit';
    return `
      <div class="audit-entry ${cls}">
        <div>
          <span class="badge badge-${l.user_role}">${l.user_role.replace('_',' ')}</span>
        </div>
        <div>
          <div class="audit-text"><strong>${l.user_name}</strong> ${l.action.replace(/_/g,' ')} — ${l.details}</div>
          <div class="audit-meta">${new Date(l.timestamp).toLocaleString()} • ${l.ip_address}</div>
        </div>
      </div>`;
  }).join('');
  renderPagination('audit-pagination', d.page, d.pages, loadAuditLogs);
}

// ══════════════════════════════════════════════════════════
//  HOD EXPORT
// ══════════════════════════════════════════════════════════
async function initHodExport() {
  if (!requireAuth('hod')) return;
  document.getElementById('user-name').textContent = getUserName();
  loadNotifications();
}

async function exportData(format) {
  const params = new URLSearchParams({ format });
  ['export-dept','export-type','export-status','export-from','export-to'].forEach(id => {
    const el = document.getElementById(id);
    if (el && el.value) {
      const key = id.replace('export-','').replace('dept','department').replace('type','od_type').replace('from','date_from').replace('to','date_to');
      params.set(key, el.value);
    }
  });
  const token = localStorage.getItem('pp_token');
  const res = await fetch(`/api/hod/export?${params}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) { showToast('Export failed', 'error'); return; }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = format === 'pdf' ? 'od_report.pdf' : 'od_report.xlsx';
  a.click();
  URL.revokeObjectURL(url);
  showToast('Downloaded!', 'success');
}

// ══════════════════════════════════════════════════════════
//  EVENT HEAD DASHBOARD
// ══════════════════════════════════════════════════════════
async function initEventHeadDashboard() {
  if (!requireAuth('event_head')) return;
  document.getElementById('user-name').textContent = getUserName();
  await loadEvents();
  loadNotifications();
}

async function loadEvents() {
  const d = await apiFetch('/api/event-head/events');
  if (!d) return;
  const active = d.events.filter(e => ['draft','submitted','dept_approved'].includes(e.status));
  const past = d.events.filter(e => ['hod_approved','rejected'].includes(e.status));
  renderEventCards('active-events', active);
  renderEventCards('past-events', past);
}

function renderEventCards(containerId, events) {
  const c = document.getElementById(containerId);
  if (!c) return;
  if (!events.length) { c.innerHTML = '<div class="empty-state"><p>No events</p></div>'; return; }
  c.innerHTML = events.map(e => `
    <div class="stat-card" style="cursor:pointer">
      <div class="flex justify-between items-center mb-20" style="margin-bottom:12px">
        <h3 style="font-size:1rem;font-weight:700">${e.event_name}</h3>
        <span class="badge badge-${e.status}">${e.status.replace('_',' ')}</span>
      </div>
      <div style="font-size:0.82rem;color:var(--text-secondary);margin-bottom:4px">📅 ${e.event_date} &nbsp; 🕐 ${e.start_time} - ${e.end_time}</div>
      <div style="font-size:0.82rem;color:var(--text-secondary);margin-bottom:12px">📍 ${e.venue}</div>
      <div class="flex justify-between items-center">
        <span class="badge badge-student">👥 ${e.student_count} students</span>
        <div class="btn-group">
          ${e.status === 'draft' ? `<button class="btn btn-sm btn-outline" onclick="window.location.href='/event-head/manage-students/${e._id}'">Manage</button>
          <button class="btn btn-sm btn-success" onclick="submitEvent('${e._id}')">Submit</button>` : ''}
          ${e.status === 'rejected' ? `<button class="btn btn-sm btn-warning" onclick="resubmitEvent('${e._id}')">Resubmit</button>` : ''}
          ${['submitted','dept_approved'].includes(e.status) ? `<button class="btn btn-sm btn-outline" onclick="viewEventStatus('${e._id}')">Status</button>` : ''}
        </div>
      </div>
      ${e.rejection_reason ? `<div style="margin-top:8px;padding:8px;background:#FEF2F2;border-radius:6px;font-size:0.8rem;color:#991B1B">❌ ${e.rejection_reason}</div>` : ''}
    </div>
  `).join('');
}

async function createEvent() {
  const data = {
    event_name: document.getElementById('ev-name')?.value.trim(),
    description: document.getElementById('ev-desc')?.value.trim(),
    venue: document.getElementById('ev-venue')?.value.trim(),
    event_date: document.getElementById('ev-date')?.value,
    start_time: document.getElementById('ev-start')?.value,
    end_time: document.getElementById('ev-end')?.value,
  };
  if (!data.event_name || !data.venue || !data.event_date || !data.start_time || !data.end_time) {
    showToast('Fill all required fields', 'warning'); return;
  }
  const d = await apiFetch('/api/event-head/events', { method: 'POST', body: JSON.stringify(data) });
  if (d) { showToast('Event created!', 'success'); closeModal('create-event-modal'); loadEvents(); }
}

async function submitEvent(id) {
  if (!confirm('Submit event for approval? Student list will be locked.')) return;
  const d = await apiFetch(`/api/event-head/events/${id}/submit`, { method: 'POST' });
  if (d) { showToast('Submitted!', 'success'); loadEvents(); }
}

async function resubmitEvent(id) {
  const d = await apiFetch(`/api/event-head/events/${id}/resubmit`, { method: 'POST' });
  if (d) { showToast('Resubmitted!', 'success'); loadEvents(); }
}

async function viewEventStatus(id) {
  const d = await apiFetch(`/api/event-head/events/${id}/status`);
  if (!d) return;
  const body = document.getElementById('event-status-body');
  if (body) {
    body.innerHTML = `<table class="data-table"><thead><tr><th>Roll No</th><th>Name</th><th>Dept</th><th>Status</th></tr></thead><tbody>
      ${d.students.map(s => `<tr><td>${s.roll_no}</td><td>${s.student_name}</td><td>${s.department}</td><td><span class="badge badge-${s.status}">${s.status.replace('_',' ')}</span></td></tr>`).join('')}
    </tbody></table>`;
  }
  openModal('event-status-modal');
}

// ══════════════════════════════════════════════════════════
//  MANAGE STUDENTS PAGE
// ══════════════════════════════════════════════════════════
async function initManageStudents(eventId) {
  if (!requireAuth('event_head')) return;
  document.getElementById('user-name').textContent = getUserName();
  await loadEventStudents(eventId);
  loadNotifications();
}

async function loadEventStudents(eventId) {
  const d = await apiFetch(`/api/event-head/events/${eventId}/status`);
  if (!d) return;
  const tbody = document.getElementById('students-tbody');
  if (!tbody) return;
  tbody.innerHTML = d.students.map(s => `
    <tr>
      <td>${s.roll_no}</td>
      <td>${s.student_name}</td>
      <td>${s.department}</td>
      <td>${s.year}</td>
      <td><span class="badge badge-${s.status}">${s.status.replace('_',' ')}</span></td>
      <td>${s.status === 'draft' ? `<button class="btn btn-sm btn-danger" onclick="removeStudent('${eventId}','${s.student_id}')">Remove</button>` : '🔒'}</td>
    </tr>
  `).join('');
}

async function addStudent(eventId) {
  const rollNo = document.getElementById('add-roll-no')?.value.trim();
  if (!rollNo) { showToast('Enter roll number', 'warning'); return; }
  const d = await apiFetch(`/api/event-head/events/${eventId}/students`, {
    method: 'POST', body: JSON.stringify({ roll_no: rollNo })
  });
  if (d) { showToast(`Added ${d.student.name}`, 'success'); document.getElementById('add-roll-no').value = ''; loadEventStudents(eventId); }
}

async function removeStudent(eventId, studentId) {
  const d = await apiFetch(`/api/event-head/events/${eventId}/students/remove/${studentId}`, { method: 'POST' });
  if (d) { showToast('Removed', 'success'); loadEventStudents(eventId); }
}

// ══════════════════════════════════════════════════════════
//  FACULTY DASHBOARD
// ══════════════════════════════════════════════════════════
async function initFacultyDashboard() {
  if (!requireAuth('faculty')) return;
  document.getElementById('user-name').textContent = getUserName();
  loadNotifications();
}

async function searchOD() {
  const rollNo = document.getElementById('search-roll')?.value.trim();
  const passId = document.getElementById('search-pass-id')?.value.trim();
  if (!rollNo && !passId) { showToast('Enter roll number or pass ID', 'warning'); return; }
  const params = new URLSearchParams();
  if (rollNo) params.set('roll_no', rollNo);
  if (passId) params.set('pass_id', passId);
  const d = await apiFetch(`/api/faculty/search?${params}`);
  if (!d) return;
  const result = document.getElementById('search-result');
  if (!result) return;
  if (!d.found) { result.innerHTML = '<div class="empty-state"><p>Student not found</p></div>'; return; }
  const s = d.student;
  const od = d.od;
  result.innerHTML = `
    <div class="stat-card" style="max-width:600px;margin:20px auto">
      <div class="flex items-center gap-10" style="gap:16px;margin-bottom:16px">
        <div style="width:56px;height:56px;border-radius:50%;background:var(--faculty-color);color:#fff;display:flex;align-items:center;justify-content:center;font-size:1.3rem;font-weight:700">${s.name.charAt(0)}</div>
        <div>
          <h3 style="font-size:1.1rem;font-weight:700">${s.name}</h3>
          <div style="font-size:0.82rem;color:var(--text-secondary)">${s.roll_no} • ${s.department} • Year ${s.year}</div>
        </div>
      </div>
      ${od ? `
        <div style="border-top:1px solid var(--border-color);padding-top:16px">
          <div class="flex justify-between items-center" style="margin-bottom:10px">
            <span class="badge badge-${od.od_type}">${od.od_type}</span>
            <span class="badge badge-${od.status}">${od.status.replace('_',' ')}</span>
          </div>
          <div style="font-size:0.85rem;margin-bottom:4px"><strong>${od.event_name || od.reason || ''}</strong></div>
          <div style="font-size:0.82rem;color:var(--text-secondary)">📅 ${od.od_date} &nbsp; 🕐 ${od.start_time} - ${od.end_time}</div>
          ${od.pass_id ? `<div style="margin-top:10px"><span class="badge badge-student" style="font-size:0.8rem">🎫 ${od.pass_id}</span></div>` : ''}
          ${od.hod_name ? `<div style="font-size:0.8rem;color:var(--success);margin-top:6px">✓ HOD: ${od.hod_name} (${od.approved_at ? new Date(od.approved_at).toLocaleDateString() : ''})</div>` : ''}
        </div>
      ` : '<div style="border-top:1px solid var(--border-color);padding-top:16px;color:var(--text-secondary);font-size:0.85rem">No active OD found</div>'}
    </div>`;
}

async function loadClassSummary() {
  const d = await apiFetch('/api/faculty/class-summary');
  if (!d) return;
  document.getElementById('summary-date').textContent = d.date;
  const tbody = document.getElementById('summary-tbody');
  if (tbody) {
    tbody.innerHTML = d.periods.map(p => `
      <tr>
        <td><strong>Period ${p.period}</strong></td>
        <td>${p.time}</td>
        <td><strong>${p.od_count}</strong></td>
        <td><button class="btn btn-sm btn-outline" onclick="viewPeriodDetail(${p.period})">View</button></td>
      </tr>
    `).join('');
  }
}

async function viewPeriodDetail(period) {
  const d = await apiFetch(`/api/faculty/class-summary/${period}`);
  if (!d) return;
  const body = document.getElementById('period-detail-body');
  if (body) {
    body.innerHTML = d.students.length ? `<table class="data-table"><thead><tr><th>Name</th><th>Roll No</th><th>Dept</th></tr></thead><tbody>
      ${d.students.map(s => `<tr><td>${s.name}</td><td>${s.roll_no}</td><td>${s.department}</td></tr>`).join('')}
    </tbody></table>` : '<div class="empty-state"><p>No students on OD</p></div>';
  }
  openModal('period-detail-modal');
}

// ══════════════════════════════════════════════════════════
//  STUDENT DASHBOARD
// ══════════════════════════════════════════════════════════
async function initStudentDashboard() {
  if (!requireAuth('student')) return;
  document.getElementById('user-name-display')?.setAttribute('data-name', getUserName());
  await loadMyOD();
  loadNotifications();
}

async function loadMyOD() {
  const d = await apiFetch('/api/student/my-od');
  if (!d) return;
  const s = d.student;
  const nameEl = document.getElementById('student-name');
  if (nameEl) nameEl.textContent = `${s.name} • ${s.roll_no} • ${s.department}`;
  const container = document.getElementById('od-records');
  if (!container) return;
  if (!d.records.length) { container.innerHTML = '<div class="empty-state"><div class="empty-icon">📋</div><p>No OD records yet</p></div>'; return; }
  container.innerHTML = d.records.map(r => `
    <div class="stat-card" style="margin-bottom:14px;cursor:pointer" onclick="toggleODDetail(this)">
      <div class="flex justify-between items-center">
        <div class="flex items-center gap-10" style="gap:10px">
          <span class="badge badge-${r.od_type}">${r.od_type}</span>
          <strong style="font-size:0.88rem">${r.event_name || r.reason || 'OD Request'}</strong>
        </div>
        <span class="badge badge-${r.status}">${r.status.replace('_',' ')}</span>
      </div>
      <div style="font-size:0.8rem;color:var(--text-secondary);margin-top:6px">📅 ${r.od_date} &nbsp; 🕐 ${r.start_time} - ${r.end_time}</div>
      <div class="od-detail hidden" style="margin-top:14px;padding-top:14px;border-top:1px solid var(--border-color)">
        ${r.dept_rejection_reason ? `<div style="color:var(--error);font-size:0.82rem;margin-bottom:6px">❌ Dept: ${r.dept_rejection_reason}</div>` : ''}
        ${r.hod_rejection_reason ? `<div style="color:var(--error);font-size:0.82rem;margin-bottom:6px">❌ HOD: ${r.hod_rejection_reason}</div>` : ''}
        ${r.pass_id ? `<div style="margin-bottom:8px"><span class="badge badge-student" style="font-size:0.82rem">🎫 Pass: ${r.pass_id}</span></div>` : ''}
        <div class="btn-group">
          ${r.status === 'rejected' && r.reapply_count < 2 ? `<button class="btn btn-sm btn-warning" onclick="event.stopPropagation();reapplyOD('${r._id}')">Reapply (${2 - r.reapply_count} left)</button>` : ''}
          ${r.status === 'rejected' && r.reapply_count >= 2 ? `<span style="font-size:0.8rem;color:var(--text-secondary)">Max reapply reached. Contact HOD.</span>` : ''}
          <button class="btn btn-sm btn-outline" onclick="event.stopPropagation();viewTimeline('${r._id}')">Timeline</button>
          ${r.status === 'hod_approved' ? `<button class="btn btn-sm btn-primary" onclick="event.stopPropagation();viewPass('${r._id}')">View Pass</button>
          <button class="btn btn-sm btn-success" onclick="event.stopPropagation();downloadPass('${r._id}')">📥 Download PDF</button>` : ''}
        </div>
      </div>
    </div>
  `).join('');
}

function toggleODDetail(el) { el.querySelector('.od-detail')?.classList.toggle('hidden'); }

async function applyIndividualOD() {
  const fd = new FormData();
  fd.append('reason', document.getElementById('od-reason')?.value.trim());
  fd.append('od_date', document.getElementById('od-date')?.value);
  fd.append('start_time', document.getElementById('od-start')?.value);
  fd.append('end_time', document.getElementById('od-end')?.value);
  const fileInput = document.getElementById('od-document');
  if (fileInput?.files[0]) fd.append('document', fileInput.files[0]);
  if (!fd.get('reason') || !fd.get('od_date') || !fd.get('start_time') || !fd.get('end_time')) {
    showToast('Fill all required fields', 'warning'); return;
  }
  const d = await apiFetch('/api/student/individual-od', { method: 'POST', body: fd, headers: {} });
  if (d) { showToast('OD submitted!', 'success'); closeModal('apply-od-modal'); loadMyOD(); }
}

async function reapplyOD(id) {
  const d = await apiFetch(`/api/student/individual-od/reapply/${id}`, { method: 'POST', body: JSON.stringify({}) });
  if (d) { showToast('Reapplied!', 'success'); loadMyOD(); }
}

async function viewTimeline(id) {
  const d = await apiFetch(`/api/student/od-status/${id}`);
  if (!d) return;
  const body = document.getElementById('timeline-body');
  if (body) {
    body.innerHTML = `<div class="timeline">
      ${d.timeline.map(t => `
        <div class="timeline-step ${t.done ? 'done' : ''} ${!t.done && d.timeline.indexOf(t) === d.timeline.findIndex(x => !x.done) ? 'active' : ''}">
          <div class="timeline-dot">${t.done ? '✓' : (d.timeline.indexOf(t) + 1)}</div>
          <div class="timeline-label">${t.step}${t.date ? '<br>' + new Date(t.date).toLocaleDateString() : ''}${t.reason ? '<br><span style="color:var(--error)">' + t.reason + '</span>' : ''}</div>
        </div>
      `).join('')}
    </div>`;
  }
  openModal('timeline-modal');
}

async function viewPass(id) {
  const d = await apiFetch(`/api/student/od-pass/${id}`);
  if (!d) return;
  const p = d.pass_data;
  const body = document.getElementById('pass-body');
  if (body) {
    body.innerHTML = `
      <div class="od-pass-card">
        <div class="pass-header">
          <div class="pass-brand"><h3>PassProof</h3><small>Smart OD Management System</small></div>
          <div class="pass-id">${p.pass_id}</div>
        </div>
        <div class="pass-details-grid">
          <div class="pass-detail-item"><label>Name</label><p>${p.student_name}</p></div>
          <div class="pass-detail-item"><label>Roll No</label><p>${p.roll_no}</p></div>
          <div class="pass-detail-item"><label>Department</label><p>${p.department}</p></div>
          <div class="pass-detail-item"><label>Year</label><p>${p.year}</p></div>
          <div class="pass-detail-item"><label>OD Type</label><p>${p.od_type}</p></div>
          <div class="pass-detail-item"><label>Event/Reason</label><p>${p.event_name || p.reason || '-'}</p></div>
          <div class="pass-detail-item"><label>Date</label><p>${p.od_date}</p></div>
          <div class="pass-detail-item"><label>Time</label><p>${p.start_time} - ${p.end_time}</p></div>
        </div>
        <div class="pass-stamp">✓ HOD APPROVED</div>
        <div style="font-size:0.8rem;color:var(--text-secondary);margin-top:6px">HOD: ${p.hod_name} • ${p.approved_at ? new Date(p.approved_at).toLocaleDateString() : ''}</div>
      </div>`;
  }
  openModal('pass-modal');
}

async function downloadPass(id) {
  const token = localStorage.getItem('pp_token');
  const res = await fetch(`/api/student/od-pass/${id}/download`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) { showToast('Download failed', 'error'); return; }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = 'od_pass.pdf'; a.click();
  URL.revokeObjectURL(url);
  showToast('Downloaded!', 'success');
}

// ══════════════════════════════════════════════════════════
//  SHARED HELPERS
// ══════════════════════════════════════════════════════════
function setText(id, val) { const el = document.getElementById(id); if (el) el.textContent = val ?? '—'; }

function openModal(id) { document.getElementById(id)?.classList.add('show'); }
function closeModal(id) { document.getElementById(id)?.classList.remove('show'); }

function renderODTable(tbodyId, records, mode) {
  const tbody = document.getElementById(tbodyId);
  if (!tbody) return;
  if (!records.length) { tbody.innerHTML = '<tr><td colspan="8" class="text-center" style="padding:32px;color:var(--text-secondary)">No records</td></tr>'; return; }
  tbody.innerHTML = records.map(r => `
    <tr>
      ${mode === 'dept_head' || mode === 'hod' ? `<td class="checkbox-cell"><input type="checkbox" class="od-check" data-id="${r._id}"></td>` : ''}
      <td><span class="badge badge-${r.od_type}">${r.od_type}</span></td>
      <td><strong>${r.student_name}</strong><br><span style="font-size:0.75rem;color:var(--text-secondary)">${r.roll_no}</span></td>
      ${mode === 'hod' ? `<td>${r.department || ''}</td>` : ''}
      <td>${r.event_name || r.reason || '-'}</td>
      <td>${r.od_date}</td>
      <td>${r.start_time} - ${r.end_time}</td>
      <td><span class="badge badge-${r.status}">${r.status.replace('_',' ')}</span></td>
      <td>
        ${mode === 'dept_head' ? `<div class="btn-group"><button class="btn btn-sm btn-success" onclick="deptApprove('${r._id}')">✓</button><button class="btn btn-sm btn-danger" onclick="deptReject('${r._id}')">✕</button></div>` : ''}
        ${mode === 'hod' ? `<div class="btn-group"><button class="btn btn-sm btn-outline" onclick="uploadLetter('${r._id}')">📎</button><button class="btn btn-sm btn-success" onclick="hodApprove('${r._id}')">✓</button><button class="btn btn-sm btn-danger" onclick="hodReject('${r._id}')">✕</button></div>` : ''}
      </td>
    </tr>
  `).join('');
}

function renderPagination(containerId, current, total, callback) {
  const c = document.getElementById(containerId);
  if (!c || total <= 1) { if (c) c.innerHTML = ''; return; }
  let html = `<button class="page-btn" onclick="${callback.name}(${current - 1})" ${current <= 1 ? 'disabled' : ''}>‹</button>`;
  for (let i = 1; i <= total; i++) {
    html += `<button class="page-btn ${i === current ? 'active' : ''}" onclick="${callback.name}(${i})">${i}</button>`;
  }
  html += `<button class="page-btn" onclick="${callback.name}(${current + 1})" ${current >= total ? 'disabled' : ''}>›</button>`;
  c.innerHTML = html;
}

// Tab switching
function switchTab(tab, group) {
  document.querySelectorAll(`.${group} .tab-btn`).forEach(b => b.classList.remove('active'));
  document.querySelectorAll(`.${group}-panel`).forEach(p => p.classList.remove('active'));
  document.querySelector(`[data-tab="${tab}"]`)?.classList.add('active');
  document.getElementById(`panel-${tab}`)?.classList.add('active');
}

// Close modal on overlay click
document.addEventListener('click', (e) => {
  if (e.target.classList.contains('modal-overlay')) {
    e.target.classList.remove('show');
  }
});

// Close notif dropdown on outside click
document.addEventListener('click', (e) => {
  if (!e.target.closest('.notif-bell') && !e.target.closest('.notif-dropdown')) {
    document.querySelector('.notif-dropdown')?.classList.remove('show');
  }
});
