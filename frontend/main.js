// State management
const state = {
    currentView: 'home', // home, loading, results
    analysisStatus: null,
    summaryData: null,
    pollInterval: null,
    loadingMessages: [
        'Cloning repository...',
        'Extracting dependencies...',
        'Scanning files...',
        'Sending to NVIDIA NIM...',
        'Building your wiki...'
    ],
    currentMessageIndex: 0
};

// DOM Elements
const homeState = document.getElementById('homeState');
const loadingState = document.getElementById('loadingState');
const resultsState = document.getElementById('resultsState');
const searchForm = document.getElementById('searchForm');
const repoUrlInput = document.getElementById('repoUrl');
const loadingMessage = document.getElementById('loadingMessage');
const backButton = document.getElementById('backButton');
const themeToggle = document.getElementById('themeToggle');
const sunIcon = document.getElementById('sunIcon');
const moonIcon = document.getElementById('moonIcon');

// Tab buttons
const tabBtns = document.querySelectorAll('.tab-btn');
const tabContents = document.querySelectorAll('.tab-content');

// Initialize Mermaid
mermaid.initialize({
    startOnLoad: false,
    theme: 'dark',
    themeVariables: {
        primaryColor: '#1f2937',
        primaryTextColor: '#ffffff',
        primaryBorderColor: '#3B82F6',
        lineColor: '#6b7280',
        secondaryColor: '#374151',
        tertiaryColor: '#1f2937',
        background: '#000000'
    }
});

// View switching
function showView(view) {
    state.currentView = view;
    homeState.classList.add('hidden');
    loadingState.classList.add('hidden');
    resultsState.classList.add('hidden');
    
    switch(view) {
        case 'home':
            homeState.classList.remove('hidden');
            break;
        case 'loading':
            loadingState.classList.remove('hidden');
            startLoadingAnimation();
            break;
        case 'results':
            resultsState.classList.remove('hidden');
            stopLoadingAnimation();
            break;
    }
}

// Loading animation
function startLoadingAnimation() {
    state.currentMessageIndex = 0;
    loadingMessage.textContent = state.loadingMessages[0];
    
    state.pollInterval = setInterval(() => {
        state.currentMessageIndex = (state.currentMessageIndex + 1) % state.loadingMessages.length;
        loadingMessage.textContent = state.loadingMessages[state.currentMessageIndex];
    }, 2000);
}

function stopLoadingAnimation() {
    if (state.pollInterval) {
        clearInterval(state.pollInterval);
        state.pollInterval = null;
    }
}

// API Calls
async function startAnalysis(url) {
    try {
        const response = await fetch('/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url })
        });
        
        if (!response.ok) {
            throw new Error('Failed to start analysis');
        }
        
        const data = await response.json();
        if (data.started) {
            showView('loading');
            pollStatus();
        }
    } catch (error) {
        console.error('Error starting analysis:', error);
        alert('Failed to start analysis. Please try again.');
        showView('home');
    }
}

async function pollStatus() {
    const checkStatus = async () => {
        try {
            const response = await fetch('/status');
            const data = await response.json();
            
            // Update loading message based on status
            if (data.status) {
                const statusMap = {
                    'cloning': 'Cloning repository...',
                    'scanning': 'Scanning files...',
                    'analyzing': 'Sending to NVIDIA NIM...',
                    'building': 'Building your wiki...',
                    'done': 'Analysis complete!'
                };
                
                if (statusMap[data.status]) {
                    loadingMessage.textContent = statusMap[data.status];
                }
            }
            
            if (data.status === 'done') {
                await fetchSummary();
                return;
            } else if (data.status === 'error') {
                alert('Analysis failed: ' + (data.message || 'Unknown error'));
                showView('home');
                return;
            }
            
            // Continue polling
            setTimeout(checkStatus, 2000);
        } catch (error) {
            console.error('Error polling status:', error);
            setTimeout(checkStatus, 2000);
        }
    };
    
    checkStatus();
}

async function fetchSummary() {
    try {
        const response = await fetch('/summary');
        if (!response.ok) {
            throw new Error('Failed to fetch summary');
        }
        
        state.summaryData = await response.json();
        renderResults(state.summaryData);
        showView('results');
    } catch (error) {
        console.error('Error fetching summary:', error);
        alert('Failed to load results. Please try again.');
        showView('home');
    }
}

// Render results
function renderResults(data) {
    // Overview Tab
    document.getElementById('projectName').textContent = data.project_name || 'Unknown Project';
    document.getElementById('oneLiner').textContent = data.one_liner || '';
    document.getElementById('summary').textContent = data.summary || 'No summary available';
    
    // Tech Stack
    const techStackContainer = document.getElementById('techStack');
    techStackContainer.innerHTML = '';
    (data.tech_stack || []).forEach(tech => {
        const badge = document.createElement('span');
        const techLower = tech.toLowerCase();
        let badgeClass = 'badge-default';
        
        if (techLower.includes('python')) badgeClass = 'badge-python';
        else if (techLower.includes('javascript')) badgeClass = 'badge-javascript';
        else if (techLower.includes('typescript')) badgeClass = 'badge-typescript';
        else if (techLower.includes('rust')) badgeClass = 'badge-rust';
        else if (techLower.includes('go')) badgeClass = 'badge-go';
        else if (techLower.includes('java')) badgeClass = 'badge-java';
        else if (techLower.includes('react')) badgeClass = 'badge-react';
        else if (techLower.includes('node')) badgeClass = 'badge-nodejs';
        
        badge.className = `px-3 py-1 rounded-full text-sm font-medium ${badgeClass}`;
        badge.textContent = tech;
        techStackContainer.appendChild(badge);
    });
    
    // Entry Points
    const entryPointsContainer = document.getElementById('entryPoints');
    entryPointsContainer.innerHTML = '';
    (data.entry_points || []).forEach(ep => {
        const li = document.createElement('li');
        li.className = 'text-gray-400 flex items-center gap-2';
        li.innerHTML = `<span class="text-blue-500">→</span> ${escapeHtml(ep)}`;
        entryPointsContainer.appendChild(li);
    });
    
    // Patterns
    const patternsContainer = document.getElementById('patterns');
    patternsContainer.innerHTML = '';
    (data.notable_patterns || []).forEach(pattern => {
        const li = document.createElement('li');
        li.className = 'text-gray-400 flex items-start gap-2';
        li.innerHTML = `<span class="text-blue-500 mt-1">•</span> ${escapeHtml(pattern)}`;
        patternsContainer.appendChild(li);
    });
    
    // Modules Tab
    const modulesGrid = document.getElementById('modulesGrid');
    modulesGrid.innerHTML = '';
    (data.key_modules || []).forEach(module => {
        const card = document.createElement('div');
        card.className = 'hover-card bg-gray-900 rounded-xl p-6 border-l-4 border-blue-500 border-t border-r border-b border-gray-800';
        card.innerHTML = `
            <h4 class="font-bold text-white mb-2">${escapeHtml(module.name)}</h4>
            <p class="text-gray-400 text-sm">${escapeHtml(module.purpose)}</p>
        `;
        modulesGrid.appendChild(card);
    });
    
    // Dependencies Tab
    renderDependencies(data.dependencies || []);
}

function renderDependencies(dependencies) {
    const container = document.getElementById('depsContainer');
    container.innerHTML = '';
    
    if (dependencies.length === 0) {
        container.innerHTML = '<p class="text-gray-500 text-center py-8">No dependencies found</p>';
        return;
    }
    
    dependencies.forEach(group => {
        const groupDiv = document.createElement('div');
        groupDiv.className = 'mb-8';
        
        const header = document.createElement('h3');
        header.className = 'text-lg font-semibold text-white mb-4';
        header.textContent = `${group.language} (${group.package_manager})`;
        groupDiv.appendChild(header);
        
        const tableContainer = document.createElement('div');
        tableContainer.className = 'bg-gray-900 rounded-xl border border-gray-800 overflow-hidden';
        
        const table = document.createElement('table');
        table.className = 'w-full text-left';
        
        const thead = document.createElement('thead');
        thead.innerHTML = `
            <tr class="border-b border-gray-800">
                <th class="px-6 py-3 text-gray-400 font-medium">Name</th>
                <th class="px-6 py-3 text-gray-400 font-medium">Version</th>
            </tr>
        `;
        table.appendChild(thead);
        
        const tbody = document.createElement('tbody');
        (group.dependencies || []).forEach((dep, index) => {
            const tr = document.createElement('tr');
            tr.className = index % 2 === 0 ? 'bg-gray-900' : 'bg-gray-800/50';
            tr.innerHTML = `
                <td class="px-6 py-3 text-gray-300 font-mono text-sm">${escapeHtml(dep.name)}</td>
                <td class="px-6 py-3 text-blue-400 font-mono text-sm">${escapeHtml(dep.version)}</td>
            `;
            tbody.appendChild(tr);
        });
        
        table.appendChild(tbody);
        tableContainer.appendChild(table);
        groupDiv.appendChild(tableContainer);
        container.appendChild(groupDiv);
    });
}

// Store for diagram content
let currentDiagramContent = '';
let isEditMode = false;

async function loadArchitectureDiagram() {
    const diagramContainer = document.getElementById('mermaidDiagram');
    const placeholder = document.getElementById('diagramPlaceholder');
    const errorContainer = document.getElementById('diagramError');
    
    // Don't reload if already loaded and not in edit mode
    if (diagramContainer.getAttribute('data-loaded') === 'true' && !isEditMode) {
        return;
    }
    
    try {
        // Try to fetch architecture.mmd from public directory
        const response = await fetch('/architecture.mmd?t=' + Date.now());
        if (response.ok) {
            const mmdContent = await response.text();
            // Check if we got HTML (fallback) instead of mermaid content
            if (mmdContent.trim().startsWith('<!DOCTYPE') || mmdContent.trim().startsWith('<html')) {
                throw new Error('Diagram not found');
            }
            
            // Store content
            currentDiagramContent = mmdContent.trim();
            
            // Clear previous content
            diagramContainer.innerHTML = '';
            errorContainer?.classList.add('hidden');
            
            // Create a new div for mermaid content
            const mermaidDiv = document.createElement('div');
            mermaidDiv.className = 'mermaid';
            mermaidDiv.textContent = currentDiagramContent;
            diagramContainer.appendChild(mermaidDiv);
            
            diagramContainer.classList.remove('hidden');
            placeholder.classList.add('hidden');
            
            // Render mermaid diagram
            try {
                await mermaid.run({ querySelector: '#mermaidDiagram .mermaid' });
                diagramContainer.setAttribute('data-loaded', 'true');
            } catch (renderError) {
                console.error('Mermaid render error:', renderError);
                showDiagramError('Failed to render diagram. The syntax may be invalid.');
            }
        } else {
            throw new Error('Diagram not found');
        }
    } catch (error) {
        console.error('Error loading diagram:', error);
        diagramContainer.classList.add('hidden');
        placeholder.classList.remove('hidden');
    }
}

function showDiagramError(message) {
    const errorContainer = document.getElementById('diagramError');
    if (errorContainer) {
        errorContainer.textContent = message;
        errorContainer.classList.remove('hidden');
    }
}

function toggleEditMode() {
    isEditMode = !isEditMode;
    const editor = document.getElementById('diagramEditor');
    const viewer = document.getElementById('mermaidDiagram');
    const editBtn = document.getElementById('editDiagramBtn');
    
    if (isEditMode) {
        // Show editor
        editor.classList.remove('hidden');
        viewer.classList.add('hidden');
        editBtn.textContent = 'View Diagram';
        editBtn.classList.add('bg-green-600');
        editBtn.classList.remove('bg-gray-700');
    } else {
        // Show viewer
        editor.classList.add('hidden');
        viewer.classList.remove('hidden');
        editBtn.textContent = 'Edit Diagram';
        editBtn.classList.remove('bg-green-600');
        editBtn.classList.add('bg-gray-700');
        
        // Reload diagram if content changed
        const diagramContainer = document.getElementById('mermaidDiagram');
        diagramContainer.setAttribute('data-loaded', 'false');
        loadArchitectureDiagram();
    }
}

async function saveDiagram() {
    const editor = document.getElementById('diagramCode');
    const content = editor.value.trim();
    
    if (!content) {
        alert('Diagram content cannot be empty');
        return;
    }
    
    try {
        // Save to server
        const response = await fetch('/save-diagram', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ content })
        });
        
        if (response.ok) {
            currentDiagramContent = content;
            toggleEditMode(); // Switch back to view mode
        } else {
            alert('Failed to save diagram');
        }
    } catch (error) {
        console.error('Error saving diagram:', error);
        alert('Error saving diagram');
    }
}

function downloadDiagram() {
    if (!currentDiagramContent) return;
    
    const blob = new Blob([currentDiagramContent], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'architecture.mmd';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// Tab switching
function switchTab(tabName) {
    // Update buttons
    tabBtns.forEach(btn => {
        if (btn.dataset.tab === tabName) {
            btn.classList.add('bg-blue-600', 'text-white');
            btn.classList.remove('bg-gray-800', 'text-gray-400');
        } else {
            btn.classList.remove('bg-blue-600', 'text-white');
            btn.classList.add('bg-gray-800', 'text-gray-400');
        }
    });
    
    // Update content
    tabContents.forEach(content => {
        content.classList.add('hidden');
    });
    document.getElementById(`${tabName}Tab`).classList.remove('hidden');
    
    // Load architecture diagram when switching to architecture tab
    if (tabName === 'architecture') {
        loadArchitectureDiagram();
    }
}

// Event Listeners
searchForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const url = repoUrlInput.value.trim();
    if (url) {
        startAnalysis(url);
    }
});

backButton.addEventListener('click', () => {
    repoUrlInput.value = '';
    // Reset architecture diagram loaded state
    const diagramContainer = document.getElementById('mermaidDiagram');
    if (diagramContainer) {
        diagramContainer.setAttribute('data-loaded', 'false');
        diagramContainer.innerHTML = '';
    }
    showView('home');
});

themeToggle.addEventListener('click', () => {
    // Toggle between dark/light (dark is default)
    document.body.classList.toggle('light-mode');
    
    if (document.body.classList.contains('light-mode')) {
        sunIcon.classList.remove('hidden');
        moonIcon.classList.add('hidden');
    } else {
        sunIcon.classList.add('hidden');
        moonIcon.classList.remove('hidden');
    }
});

tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
        switchTab(btn.dataset.tab);
    });
});

// Utility functions
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Check if there's already a summary on load
window.addEventListener('load', async () => {
    try {
        const response = await fetch('/summary');
        if (response.ok) {
            state.summaryData = await response.json();
        }
    } catch (error) {
        // No existing summary, that's fine
    }
});
