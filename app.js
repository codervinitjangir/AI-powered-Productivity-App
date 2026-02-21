/**
 * AI PRODUCTIVITY DASHBOARD - 10/10 Premium App Logic
 * Features: View Routing, LocalStorage sync, Debounced Search, Event Delegation
 */

// --- STATE MANAGEMENT ---
const AppState = {
    tasks: JSON.parse(localStorage.getItem('ai_todo_tasks')) || [],
    currentView: 'view-tasks',
    filter: 'all',
    sort: 'default',
    searchQuery: '',
    isEditing: false,
    editingId: null,
    isOffline: !navigator.onLine
};

// --- DOM ELEMENTS ---
const Elements = {
    // Navigation
    sidebar: document.getElementById('sidebar'),
    navItems: document.querySelectorAll('.nav-item[data-target]'),
    viewTitle: document.getElementById('current-view-title'),
    viewSubtitle: document.getElementById('current-view-subtitle'),
    views: document.querySelectorAll('.view'),
    mobileMenuBtn: document.getElementById('mobile-menu-btn'),

    // Header & States
    themeToggle: document.getElementById('theme-toggle'),
    iconSun: document.querySelector('.icon-sun'),
    iconMoon: document.querySelector('.icon-moon'),
    syncIndicator: document.getElementById('sync-indicator'),
    
    // Tasks UI
    searchInput: document.getElementById('task-search'),
    filterChips: document.querySelectorAll('.filter-chip'),
    sortSelect: document.getElementById('task-sort'),
    taskList: document.getElementById('task-list'),
    loadingState: document.getElementById('tasks-loading-state'),
    emptyState: document.getElementById('tasks-empty-state'),
    
    // Action Dock
    fabAdd: document.getElementById('fab-add'),
    fabAI: document.getElementById('dock-ai-btn'),
    
    // Modals
    taskModalOverlay: document.getElementById('task-modal-overlay'),
    taskForm: document.getElementById('task-form'),
    taskTitle: document.getElementById('task-title'),
    taskPriority: document.getElementById('task-priority'),
    taskDueDate: document.getElementById('task-due-date'),
    taskModalCancel: document.getElementById('task-modal-cancel'),
    taskModalClose: document.getElementById('task-modal-close'),
    taskModalTitleEl: document.getElementById('task-modal-title'),
    taskAiSuggestion: document.getElementById('task-ai-suggestion'),
    
    // AI Bottom Sheet
    aiActionOverlay: document.getElementById('ai-action-overlay'),
    aiActionClose: document.getElementById('ai-action-close'),
    aiStatusText: document.getElementById('ai-status-text'),
    aiQuickInput: document.getElementById('ai-quick-input'),
    
    // Focus Timer
    timerDisplay: document.getElementById('time-left'),
    timerStartBtn: document.getElementById('timer-start'),
    timerResetBtn: document.getElementById('timer-reset'),
    timerTabs: document.querySelectorAll('.timer-tab')
};

// --- INITIALIZATION ---
document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initNetworkStatus();
    setupEventListeners();
    
    // Simulate initial loading state
    Elements.loadingState.classList.remove('hidden');
    Elements.taskList.innerHTML = '';
    
    setTimeout(() => {
        Elements.loadingState.classList.add('hidden');
        renderTasks();
    }, 600); // 600ms premium skeleton loading
});

// --- EVENT LISTENERS ---
function setupEventListeners() {
    // 1. Navigation & Routing
    Elements.navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            const target = e.currentTarget.dataset.target;
            switchView(target);
            
            // Close mobile menu if open
            if (window.innerWidth <= 768) {
                Elements.sidebar.classList.remove('mobile-open');
            }
        });
    });

    Elements.mobileMenuBtn.addEventListener('click', () => {
        Elements.sidebar.classList.toggle('mobile-open');
    });

    // 2. Theme Toggle
    Elements.themeToggle.addEventListener('click', toggleTheme);

    // 3. Modals & Action Dock
    Elements.fabAdd.addEventListener('click', () => openTaskModal());
    Elements.fabAI.addEventListener('click', openAIModal);
    
    Elements.taskModalClose.addEventListener('click', closeTaskModal);
    Elements.taskModalCancel.addEventListener('click', closeTaskModal);
    Elements.aiActionClose.addEventListener('click', closeAIModal);
    
    // Click outside to close models
    window.addEventListener('click', (e) => {
        if (e.target === Elements.taskModalOverlay) closeTaskModal();
        if (e.target === Elements.aiActionOverlay) closeAIModal();
    });

    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeTaskModal();
            closeAIModal();
        }
    });

    // 4. Task Form Submit
    Elements.taskForm.addEventListener('submit', handleTaskSubmit);

    // 5. Intelligent Task Title Input Tracker (Mock AI Suggestion)
    Elements.taskTitle.addEventListener('input', debounce((e) => {
        const val = e.target.value;
        if (val.toLowerCase().includes('plan') || val.length > 30) {
            Elements.taskAiSuggestion.classList.remove('hidden');
        } else {
            Elements.taskAiSuggestion.classList.add('hidden');
        }
    }, 400));

    // 6. Search, Filter, Sort
    Elements.searchInput.addEventListener('input', debounce((e) => {
        AppState.searchQuery = e.target.value.toLowerCase();
        renderTasks();
    }, 300));

    Elements.filterChips.forEach(chip => {
        chip.addEventListener('click', (e) => {
            Elements.filterChips.forEach(c => c.classList.remove('active'));
            e.target.classList.add('active');
            AppState.filter = e.target.dataset.filter;
            renderTasks();
        });
    });

    Elements.sortSelect.addEventListener('change', (e) => {
        AppState.sort = e.target.value;
        renderTasks();
    });

    // 7. Event Delegation for Task List items
    Elements.taskList.addEventListener('change', (e) => {
        if (e.target.matches('input[type="checkbox"]')) {
            const id = e.target.closest('.task-item').dataset.id;
            toggleTaskStatus(id, e.target.checked);
        }
    });

    Elements.taskList.addEventListener('click', (e) => {
        const editBtn = e.target.closest('.edit-btn');
        const deleteBtn = e.target.closest('.delete-btn');
        
        if (editBtn) {
            const id = editBtn.closest('.task-item').dataset.id;
            openTaskModal(id);
        } else if (deleteBtn) {
            const id = deleteBtn.closest('.task-item').dataset.id;
            deleteTask(id);
        }
    });
    
    // 8. Focus Timer mock logic
    Elements.timerTabs.forEach(tab => {
        tab.addEventListener('click', (e) => {
            Elements.timerTabs.forEach(t => t.classList.remove('active'));
            e.target.classList.add('active');
            Elements.timerDisplay.textContent = e.target.dataset.time + ":00";
        });
    });
}

// --- UTILITIES ---

// Debounce helper for performance
function debounce(func, delay) {
    let timeout;
    return function (...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), delay);
    };
}

// Ensure smooth transitions and layout reflows are minimal
function simulateSync() {
    if (AppState.isOffline) return;
    
    Elements.syncIndicator.classList.remove('synced');
    Elements.syncIndicator.classList.add('syncing');
    Elements.syncIndicator.querySelector('.sync-text').textContent = "Saving...";
    
    // Delay visualization to represent network call
    setTimeout(() => {
        Elements.syncIndicator.classList.remove('syncing');
        Elements.syncIndicator.classList.add('synced');
        Elements.syncIndicator.querySelector('.sync-text').textContent = "Synced";
    }, 800);
}

// --- CORE LOGIC ---

function switchView(targetViewId) {
    // Update active nav styling
    Elements.navItems.forEach(item => {
        if (item.dataset.target === targetViewId) item.classList.add('active');
        else item.classList.remove('active');
    });

    // Hide all views, show target
    Elements.views.forEach(view => {
        if (view.id === targetViewId) view.classList.add('active');
        else view.classList.remove('active');
    });

    // Update Header Metadata
    const titles = {
        'view-tasks': { title: 'Tasks', sub: 'Organize your workflow.' },
        'view-focus': { title: 'Focus Station', sub: 'Deep work and Pomodoro timer.' },
        'view-insights': { title: 'AI Insights', sub: 'Review your productivity score.' },
        'view-ai-chat': { title: 'AI Assistant', sub: 'Talk to your intelligent partner.' }
    };
    
    Elements.viewTitle.textContent = titles[targetViewId].title;
    Elements.viewSubtitle.textContent = titles[targetViewId].sub;

    AppState.currentView = targetViewId;
}

function initTheme() {
    const savedTheme = localStorage.getItem('ai_todo_theme');
    const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    
    if (savedTheme === 'dark' || (!savedTheme && prefersDark)) {
        document.documentElement.setAttribute('data-theme', 'dark');
        Elements.iconSun.style.display = 'block';
        Elements.iconMoon.style.display = 'none';
        Elements.themeToggle.innerHTML = Elements.iconSun.outerHTML + ' Theme';
    } else {
        document.documentElement.setAttribute('data-theme', 'light');
        Elements.iconSun.style.display = 'none';
        Elements.iconMoon.style.display = 'block';
        Elements.themeToggle.innerHTML = Elements.iconMoon.outerHTML + ' Theme';
    }
}

function toggleTheme() {
    const currentTheme = document.documentElement.getAttribute('data-theme');
    let newTheme = 'dark';
    if (currentTheme === 'dark') {
        newTheme = 'light';
    }
    
    document.documentElement.setAttribute('data-theme', newTheme);
    localStorage.setItem('ai_todo_theme', newTheme);
    
    // Re-render toggle icon
    if (newTheme === 'dark') {
        Elements.themeToggle.innerHTML = '<svg class="icon-sun" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"></circle><line x1="12" y1="1" x2="12" y2="3"></line><line x1="12" y1="21" x2="12" y2="23"></line><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line><line x1="1" y1="12" x2="3" y2="12"></line><line x1="21" y1="12" x2="23" y2="12"></line><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line></svg> Theme';
    } else {
        Elements.themeToggle.innerHTML = '<svg class="icon-moon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg> Theme';
    }
}

function initNetworkStatus() {
    window.addEventListener('online', () => {
        AppState.isOffline = false;
        Elements.syncIndicator.classList.remove('syncing');
        Elements.syncIndicator.classList.add('synced');
        Elements.syncIndicator.querySelector('.sync-text').textContent = "Online - Synced";
    });
    
    window.addEventListener('offline', () => {
        AppState.isOffline = true;
        Elements.syncIndicator.classList.remove('syncing', 'synced');
        Elements.syncIndicator.querySelector('.sync-text').textContent = "Offline (Local)";
        Elements.syncIndicator.querySelector('.sync-dot').style.backgroundColor = 'var(--text-muted)';
    });
}

// --- TASK CRUD ---

function saveTasks() {
    localStorage.setItem('ai_todo_tasks', JSON.stringify(AppState.tasks));
    simulateSync();
}

function openTaskModal(editingId = null) {
    AppState.isEditing = !!editingId;
    AppState.editingId = editingId;
    
    Elements.taskAiSuggestion.classList.add('hidden');
    
    if (editingId) {
        const task = AppState.tasks.find(t => t.id === editingId);
        if (task) {
            Elements.taskModalTitleEl.textContent = "Edit Task";
            Elements.taskTitle.value = task.title;
            Elements.taskPriority.value = task.priority;
            Elements.taskDueDate.value = task.dueDate || "";
        }
    } else {
        Elements.taskModalTitleEl.textContent = "Create Task";
        Elements.taskForm.reset();
        Elements.taskDueDate.value = new Date().toISOString().split('T')[0];
    }
    
    Elements.taskModalOverlay.classList.add('active');
    setTimeout(() => Elements.taskTitle.focus(), 100);
}

function closeTaskModal() {
    Elements.taskModalOverlay.classList.remove('active');
    setTimeout(() => Elements.taskForm.reset(), 300);
}

function openAIModal() {
    Elements.aiActionOverlay.classList.add('active');
    Elements.aiStatusText.textContent = "Listening... Tell me your plans.";
    setTimeout(() => Elements.aiQuickInput.focus(), 100);
}

function closeAIModal() {
    Elements.aiActionOverlay.classList.remove('active');
}

function handleTaskSubmit(e) {
    e.preventDefault();
    
    const title = Elements.taskTitle.value.trim();
    if (!title) return; // Prevent empty submit

    const priority = Elements.taskPriority.value;
    const dueDate = Elements.taskDueDate.value;

    if (AppState.isEditing) {
        const tIndex = AppState.tasks.findIndex(t => t.id === AppState.editingId);
        if (tIndex !== -1) {
            AppState.tasks[tIndex].title = title;
            AppState.tasks[tIndex].priority = priority;
            AppState.tasks[tIndex].dueDate = dueDate;
        }
    } else {
        const newTask = {
            id: 'task_' + Date.now(),
            title,
            priority,
            dueDate,
            completed: false,
            createdAt: Date.now()
        };
        AppState.tasks.unshift(newTask); // Add to top
    }

    saveTasks();
    closeTaskModal();
    renderTasks();
}

function toggleTaskStatus(id, isCompleted) {
    const task = AppState.tasks.find(t => t.id === id);
    if (task) {
        task.completed = isCompleted;
        saveTasks();
        
        // Targeted DOM update vs full re-render for performance
        if (AppState.filter === 'all') {
            const taskEl = document.querySelector(`[data-id="${id}"]`);
            if (isCompleted) taskEl.classList.add('completed');
            else taskEl.classList.remove('completed');
        } else {
            // Re-render if filter is active, with delay for visual feedback
            setTimeout(() => renderTasks(), 300);
        }
    }
}

function deleteTask(id) {
    const taskEl = document.querySelector(`[data-id="${id}"]`);
    if (taskEl) {
        // Exit animation
        taskEl.style.transform = 'scale(0.95) translateX(20px)';
        taskEl.style.opacity = '0';
        
        setTimeout(() => {
            AppState.tasks = AppState.tasks.filter(t => t.id !== id);
            saveTasks();
            renderTasks();
        }, 200);
    } else {
        AppState.tasks = AppState.tasks.filter(t => t.id !== id);
        saveTasks();
        renderTasks();
    }
}

// --- RENDERING ---

function escapeHTML(str) {
    return str.replace(/[&<>'"]/g, tag => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
    }[tag] || tag));
}

function renderTasks() {
    let filtered = AppState.tasks;

    // Filter
    if (AppState.filter === 'active') filtered = filtered.filter(t => !t.completed);
    if (AppState.filter === 'completed') filtered = filtered.filter(t => t.completed);

    // Search Filtering
    if (AppState.searchQuery) {
        filtered = filtered.filter(t => t.title.toLowerCase().includes(AppState.searchQuery));
    }

    // Sort
    if (AppState.sort === 'dueDate') {
        filtered.sort((a, b) => {
            if (!a.dueDate) return 1;
            if (!b.dueDate) return -1;
            return new Date(a.dueDate) - new Date(b.dueDate);
        });
    } else if (AppState.sort === 'priority') {
        const weights = { high: 3, medium: 2, low: 1 };
        filtered.sort((a, b) => weights[b.priority] - weights[a.priority]);
    } else {
        // Default: Active First, Then Chronological
        filtered.sort((a, b) => {
            if (a.completed === b.completed) return b.createdAt - a.createdAt;
            return a.completed ? 1 : -1;
        });
    }

    // DOM Updates
    Elements.taskList.innerHTML = '';
    
    if (filtered.length === 0) {
        Elements.emptyState.classList.remove('hidden');
    } else {
        Elements.emptyState.classList.add('hidden');
        
        const today = new Date();
        today.setHours(0,0,0,0);

        // Document Fragment for performance
        const fragment = document.createDocumentFragment();

        filtered.forEach(task => {
            const li = document.createElement('li');
            li.className = `task-item ${task.completed ? 'completed' : ''}`;
            li.dataset.id = task.id;

            // Priority logic
            const pText = task.priority.charAt(0).toUpperCase() + task.priority.slice(1);
            
            // Due date logic
            let dueHTML = '';
            if (task.dueDate) {
                const dateObj = new Date(task.dueDate + 'T00:00:00');
                const isOverdue = !task.completed && dateObj < today;
                const dStr = dateObj.toLocaleDateString(undefined, {month: 'short', day: 'numeric'});
                
                dueHTML = `
                    <div class="due-date ${isOverdue ? 'overdue' : ''}">
                         <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>
                         ${dStr}
                    </div>
                `;
            }

            li.innerHTML = `
                <label class="task-checkbox-container">
                    <input type="checkbox" ${task.completed ? 'checked' : ''}>
                    <div class="custom-checkbox">
                        <svg viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"></polyline></svg>
                    </div>
                </label>
                <div class="task-content">
                    <div class="task-title">${escapeHTML(task.title)}</div>
                    <div class="task-meta">
                        <span class="priority-tag priority-${task.priority}">${pText}</span>
                        ${dueHTML}
                    </div>
                </div>
                <div class="task-actions">
                    <button class="action-btn ai-suggest-btn" title="AI Subtasks">✨</button>
                    <button class="action-btn edit-btn" title="Edit">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
                    </button>
                    <button class="action-btn delete-btn" title="Delete">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
                    </button>
                </div>
            `;
            fragment.appendChild(li);
        });

        Elements.taskList.appendChild(fragment);
    }
}
