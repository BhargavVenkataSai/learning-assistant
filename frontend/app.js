// =============================================
// Learning Assistant AI — app.js (Tailwind v3)
// =============================================

const API_BASE = '/api';

let currentCourse = null;
let currentModule = null;
let showingArchived = false;

const phases = {
    dashboard: document.getElementById('phase-dashboard'),
    topic:     document.getElementById('phase-topic'),
    loading:   document.getElementById('phase-loading'),
    course:    document.getElementById('phase-course'),
    quiz:      document.getElementById('phase-quiz')
};

// ── Boot ──
document.addEventListener('DOMContentLoaded', () => {
    loadDashboard();

    document.getElementById('nav-logo').addEventListener('click', loadDashboard);
    document.getElementById('btn-nav-dashboard').addEventListener('click', loadDashboard);
    document.getElementById('btn-nav-new').addEventListener('click', () => showPhase('topic'));
    document.getElementById('btn-begin-research').addEventListener('click', generateSyllabus);
    document.getElementById('btn-complete-module').addEventListener('click', markModuleComplete);
    document.getElementById('modal-cancel').addEventListener('click', closeModal);

    // Close context menus on outside click
    document.addEventListener('click', () => {
        document.querySelectorAll('.course-menu.open').forEach(m => m.classList.remove('open'));
    });
});

// ── Phase Management ──
function showPhase(name) {
    Object.values(phases).forEach(el => {
        if (!el) return;
        el.classList.remove('active');
        el.style.display = 'none';
    });
    const el = phases[name];
    if (!el) return;
    el.style.display = '';   // let CSS handle it
    // Force reflow so animation triggers
    void el.offsetWidth;
    el.classList.add('active');
}

// ── Toast ──
function showToast(msg, type = 'info') {
    const c = document.getElementById('toast-container');
    const t = document.createElement('div');
    t.className = `toast toast-${type}`;
    t.textContent = msg;
    c.appendChild(t);
    void t.offsetWidth;
    t.classList.add('show');
    setTimeout(() => { t.classList.remove('show'); setTimeout(() => t.remove(), 300); }, 3000);
}

// ── Confirm Modal ──
function showConfirmModal(title, message, confirmLabel, onConfirm) {
    document.getElementById('modal-title').textContent   = title;
    document.getElementById('modal-message').textContent = message;

    const btn = document.getElementById('modal-confirm');
    btn.textContent = confirmLabel;
    const fresh = btn.cloneNode(true);
    btn.parentNode.replaceChild(fresh, btn);
    fresh.addEventListener('click', () => { closeModal(); onConfirm(); });

    document.getElementById('confirm-modal').classList.remove('hidden');
}

function closeModal() {
    document.getElementById('confirm-modal').classList.add('hidden');
}

// ── Emoji helper ──
function topicEmoji(topic) {
    const t = (topic || '').toLowerCase();
    if (t.includes('python'))                       return '🐍';
    if (t.includes('java') && !t.includes('script')) return '☕';
    if (t.includes('javascript') || t.includes('js')) return '🟨';
    if (t.includes('machine learning') || t.includes('ml')) return '🤖';
    if (t.includes('data'))                         return '📊';
    if (t.includes('web'))                          return '🌐';
    if (t.includes('sql') || t.includes('database')) return '🗄️';
    if (t.includes('react'))                        return '⚛️';
    if (t.includes('math'))                         return '📐';
    return '📘';
}

// ═══════════════════════════════════════════
//  DASHBOARD
// ═══════════════════════════════════════════
async function loadDashboard(archived = showingArchived) {
    showingArchived = archived;
    showPhase('dashboard');

    const toggleBtn = document.getElementById('btn-toggle-archived');
    toggleBtn.textContent = archived ? '📚 Active Courses' : '📦 Archived';

    const grid = document.getElementById('courses-grid');
    grid.innerHTML = `<div class="col-span-full text-center py-16 text-gray-500 text-sm">Loading…</div>`;

    try {
        const res = await fetch(`${API_BASE}/courses?archived=${archived}`);
        const courses = await res.json();

        if (!courses.length) {
            grid.innerHTML = `
                <div class="col-span-full flex flex-col items-center justify-center py-20 border border-dashed border-white/10 rounded-2xl text-center">
                    <div class="text-5xl mb-4">${archived ? '📦' : '📚'}</div>
                    <h3 class="font-semibold text-lg mb-1">${archived ? 'No archived courses' : 'No courses yet'}</h3>
                    <p class="text-gray-500 text-sm mb-5">${archived ? 'Archived courses will appear here.' : 'Create your first AI-powered course!'}</p>
                    ${!archived ? `<button onclick="showPhase('topic')" class="px-5 py-2.5 rounded-xl bg-gradient-to-r from-brand-600 to-blue-600 text-sm font-semibold hover:opacity-90 transition-opacity">+ New Course</button>` : ''}
                </div>`;
            return;
        }

        grid.innerHTML = '';
        courses.forEach(c => grid.appendChild(buildCourseCard(c, archived)));

    } catch (e) {
        console.error(e);
        grid.innerHTML = `<div class="col-span-full text-center py-16 text-red-400 text-sm">Failed to load. Is the backend running?</div>`;
    }
}

function buildCourseCard(course, isArchived) {
    const date = course.created_at
        ? new Date(course.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
        : '';

    const card = document.createElement('div');
    card.id = `card-${course.id}`;
    card.className = 'relative bg-white/[0.03] hover:bg-brand-600/10 border border-white/10 hover:border-brand-500/50 rounded-2xl p-5 cursor-pointer transition-all duration-200 hover:-translate-y-1 hover:shadow-xl hover:shadow-brand-600/10 group';

    card.innerHTML = `
        <div class="flex items-start justify-between mb-3">
            <span class="text-3xl">${topicEmoji(course.topic)}</span>
            <button class="opacity-0 group-hover:opacity-100 transition-opacity p-1.5 rounded-lg hover:bg-white/10 text-gray-400"
                    onclick="toggleMenu(event, ${course.id})">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor">
                    <circle cx="12" cy="5" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="12" cy="19" r="2"/>
                </svg>
            </button>
        </div>
        <h3 class="font-semibold text-base capitalize mb-1 truncate">${course.topic}</h3>
        <p class="text-gray-500 text-xs leading-relaxed line-clamp-2 mb-4">${course.objective || 'General overview'}</p>
        <div class="flex items-center justify-between">
            <span class="text-xs text-gray-600">${date}</span>
            ${isArchived ? `<span class="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-gray-700/60 text-gray-400 uppercase tracking-wide">Archived</span>` : ''}
        </div>

        <!-- Context Menu -->
        <div class="course-menu" id="menu-${course.id}">
            ${isArchived ? `
            <button class="menu-item w-full flex items-center gap-2 px-3 py-2 text-sm text-gray-300 hover:bg-white/8 hover:text-white rounded-lg transition-colors"
                    onclick="unarchiveCourse(event,${course.id})">
                ♻️ Restore
            </button>` : `
            <button class="menu-item w-full flex items-center gap-2 px-3 py-2 text-sm text-gray-300 hover:bg-white/8 hover:text-white rounded-lg transition-colors"
                    onclick="archiveCourse(event,${course.id})">
                📦 Archive
            </button>`}
            <button class="menu-item w-full flex items-center gap-2 px-3 py-2 text-sm text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
                    onclick="confirmDelete(event,${course.id},'${course.topic.replace(/'/g,"\\'")}')">
                🗑️ Delete
            </button>
        </div>
    `;

    card.addEventListener('click', e => {
        if (!e.target.closest('.course-menu') && !e.target.closest('button[onclick^="toggleMenu"]')) {
            loadCourse(course.id);
        }
    });

    return card;
}

function toggleMenu(event, id) {
    event.stopPropagation();
    document.querySelectorAll('.course-menu.open').forEach(m => { if (m.id !== `menu-${id}`) m.classList.remove('open'); });
    document.getElementById(`menu-${id}`).classList.toggle('open');
}

async function archiveCourse(event, id) {
    event.stopPropagation();
    try {
        await fetch(`${API_BASE}/courses/${id}/archive`, { method: 'PATCH' });
        showToast('Course archived', 'success');
        document.getElementById(`card-${id}`)?.remove();
        if (!document.querySelector('#courses-grid .group')) loadDashboard(false);
    } catch { showToast('Failed to archive', 'error'); }
}

async function unarchiveCourse(event, id) {
    event.stopPropagation();
    try {
        await fetch(`${API_BASE}/courses/${id}/unarchive`, { method: 'PATCH' });
        showToast('Course restored', 'success');
        loadDashboard(true);
    } catch { showToast('Failed to restore', 'error'); }
}

function confirmDelete(event, id, topic) {
    event.stopPropagation();
    document.querySelectorAll('.course-menu.open').forEach(m => m.classList.remove('open'));
    showConfirmModal(
        `Delete "${topic}"?`,
        'This permanently deletes the course and all its modules. This cannot be undone.',
        'Delete',
        () => deleteCourse(id)
    );
}

async function deleteCourse(id) {
    try {
        await fetch(`${API_BASE}/courses/${id}`, { method: 'DELETE' });
        showToast('Course deleted', 'success');
        loadDashboard(showingArchived);
    } catch { showToast('Failed to delete', 'error'); }
}

// ═══════════════════════════════════════════
//  SYLLABUS GENERATION
// ═══════════════════════════════════════════
async function generateSyllabus() {
    const topic     = document.getElementById('topic-input').value.trim();
    const objective = document.getElementById('objective-input').value.trim();
    if (!topic) { showToast('Please enter a topic.', 'error'); return; }

    showPhase('loading');
    document.getElementById('loading-message').textContent = 'Researching and building your syllabus…';

    try {
        const res = await fetch(`${API_BASE}/generate-syllabus`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ topic, objective, answers: [] })
        });
        if (!res.ok) throw new Error();
        const { course_id } = await res.json();
        loadCourse(course_id);
    } catch {
        showToast('Generation failed. Please try again.', 'error');
        showPhase('topic');
    }
}

// ═══════════════════════════════════════════
//  COURSE VIEW
// ═══════════════════════════════════════════
async function loadCourse(courseId) {
    showPhase('course');
    document.getElementById('syllabus-container').innerHTML =
        `<div class="flex justify-center py-6"><div class="w-6 h-6 border-2 border-white/10 border-t-brand-500 rounded-full animate-spin-slow"></div></div>`;

    try {
        const res = await fetch(`${API_BASE}/courses/${courseId}`);
        if (!res.ok) throw new Error();
        currentCourse = await res.json();

        document.getElementById('course-title-display').textContent = currentCourse.topic;
        renderSidebar();

        document.getElementById('module-title-display').textContent = 'Course Overview';
        document.getElementById('module-content').innerHTML = `
            <div class="flex flex-col items-center justify-center py-24 text-center">
                <div class="text-6xl mb-4">${topicEmoji(currentCourse.topic)}</div>
                <h2 class="text-2xl font-bold mb-2 capitalize">${currentCourse.topic}</h2>
                <p class="text-gray-400 text-sm max-w-sm">${currentCourse.objective || ''}</p>
                <p class="text-gray-500 text-sm mt-4">👈 Select a module from the sidebar to start learning.</p>
            </div>`;
        document.getElementById('btn-complete-module').classList.add('hidden');

    } catch {
        showToast('Failed to load course', 'error');
        loadDashboard();
    }
}

function renderSidebar() {
    const container = document.getElementById('syllabus-container');
    container.innerHTML = '';
    let total = 0, done = 0;

    currentCourse.chapters.forEach(chapter => {
        const block = document.createElement('div');
        block.className = 'space-y-0.5';

        const title = document.createElement('p');
        title.className = 'text-[10px] uppercase tracking-widest font-bold text-brand-400 px-2 mb-1.5';
        title.textContent = chapter.title;
        block.appendChild(title);

        chapter.modules.forEach(mod => {
            total++;
            if (mod.is_completed) done++;

            const item = document.createElement('button');
            item.id = `mnav-${mod.id}`;
            item.className = `w-full text-left px-3 py-2.5 rounded-xl text-sm font-medium transition-all flex items-center gap-2
                ${mod.is_completed ? 'text-gray-500 line-through' : 'text-gray-300 hover:text-white hover:bg-white/5'}`;
            item.innerHTML = `
                ${mod.is_completed
                    ? `<svg class="shrink-0 text-brand-400" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>`
                    : `<span class="w-3.5 h-3.5 shrink-0 rounded-full border border-white/20"></span>`
                }
                <span class="truncate">${mod.title}</span>`;
            item.addEventListener('click', () => loadModule(mod.id));
            block.appendChild(item);
        });

        container.appendChild(block);
    });

    // Progress bar
    const pct = total ? Math.round((done / total) * 100) : 0;
    document.getElementById('course-progress-bar').style.width = `${pct}%`;
}

// ═══════════════════════════════════════════
//  MODULE CONTENT
// ═══════════════════════════════════════════
async function loadModule(moduleId) {
    document.querySelectorAll('[id^="mnav-"]').forEach(el => {
        el.classList.remove('bg-brand-600/15', 'text-white', 'border-l-2', 'border-brand-500');
    });
    const active = document.getElementById(`mnav-${moduleId}`);
    if (active) active.classList.add('bg-brand-600/15', 'text-white');

    let foundMod = null;
    currentCourse.chapters.forEach(c => {
        const m = c.modules.find(x => x.id === moduleId);
        if (m) foundMod = m;
    });
    if (!foundMod) return;
    currentModule = foundMod;

    document.getElementById('module-title-display').textContent = foundMod.title;
    document.getElementById('module-content').innerHTML = '';
    document.getElementById('module-loading').classList.remove('hidden');
    document.getElementById('module-loading').classList.add('flex');
    document.getElementById('btn-complete-module').classList.add('hidden');

    try {
        const res = await fetch(`${API_BASE}/modules/${moduleId}`);
        if (!res.ok) throw new Error();
        const { content } = await res.json();

        document.getElementById('module-loading').classList.add('hidden');
        document.getElementById('module-loading').classList.remove('flex');
        document.getElementById('module-content').innerHTML = marked.parse(content);

        if (content.includes('```mermaid')) {
            setTimeout(() => mermaid.init(undefined, document.querySelectorAll('.language-mermaid')), 100);
        }

        if (!foundMod.is_completed) {
            document.getElementById('btn-complete-module').classList.remove('hidden');
        }

    } catch {
        document.getElementById('module-loading').classList.add('hidden');
        document.getElementById('module-loading').classList.remove('flex');
        document.getElementById('module-content').innerHTML = `<p class="text-red-400 text-center py-16">Failed to load content. Please try again.</p>`;
        showToast('Error loading module', 'error');
    }
}

async function markModuleComplete() {
    if (!currentModule) return;
    try {
        await fetch(`${API_BASE}/modules/${currentModule.id}/complete`, { method: 'POST' });
        showToast('Module completed! 🎉', 'success');
        document.getElementById('btn-complete-module').classList.add('hidden');
        currentModule.is_completed = true;
        renderSidebar();
        // Re-activate current item
        const el = document.getElementById(`mnav-${currentModule.id}`);
        if (el) el.classList.add('bg-brand-600/15', 'text-white');
    } catch { showToast('Failed to save progress', 'error'); }
}
