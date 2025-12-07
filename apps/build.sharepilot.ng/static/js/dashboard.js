// Global state
let currentJobs = [];
let currentProjects = [];
let pollingInterval = null;

// Initialize dashboard
document.addEventListener('DOMContentLoaded', function() {
    initializeDashboard();
    setupEventListeners();
    startHealthMonitoring();
});

function initializeDashboard() {
    updateStats();
    loadRecentProjects();
    checkHealth();
}

function setupEventListeners() {
    // Navigation tabs
    document.querySelectorAll('.nav-link').forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const tab = link.getAttribute('data-tab');
            showTab(tab);
        });
    });

    // Option tabs
    document.querySelectorAll('.option-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const option = tab.getAttribute('data-option');
            showOption(option);
        });
    });

    // Forms
    document.getElementById('webapp-request-form').addEventListener('submit', handleWebAppRequest);
    document.getElementById('custom-request-form').addEventListener('submit', handleCustomRequest);

    // Search functionality
    document.getElementById('project-search').addEventListener('input', filterProjects);
}

// Tab navigation
function showTab(tabName) {
    // Update navigation
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
    });
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');

    // Update content
    document.querySelectorAll('.tab-content').forEach(content => {
        content.classList.remove('active');
    });
    document.getElementById(tabName).classList.add('active');

    // Load tab-specific data
    switch(tabName) {
        case 'projects':
            loadProjects();
            break;
        case 'status':
            loadJobsStatus();
            break;
    }
}

function showOption(optionName) {
    document.querySelectorAll('.option-tab').forEach(tab => {
        tab.classList.remove('active');
    });
    document.querySelector(`[data-option="${optionName}"]`).classList.add('active');

    document.querySelectorAll('.option-form').forEach(form => {
        form.classList.remove('active');
    });
    document.getElementById(`${optionName}-form`).classList.add('active');
}

// API Health Monitoring
async function checkHealth() {
    try {
        const response = await fetch('/health');
        const data = await response.json();
        
        const statusElement = document.getElementById('api-status');
        if (data.status === 'healthy') {
            statusElement.className = 'status-badge status-healthy';
            statusElement.innerHTML = '<i class="fas fa-circle"></i> API Healthy';
            document.getElementById('crewai-status').textContent = 'Ready';
        } else {
            statusElement.className = 'status-badge status-unhealthy';
            statusElement.innerHTML = '<i class="fas fa-circle"></i> API Issues';
            document.getElementById('crewai-status').textContent = 'Unavailable';
        }
        
        return data.status === 'healthy';
    } catch (error) {
        console.error('Health check failed:', error);
        const statusElement = document.getElementById('api-status');
        statusElement.className = 'status-badge status-unhealthy';
        statusElement.innerHTML = '<i class="fas fa-circle"></i> API Offline';
        document.getElementById('crewai-status').textContent = 'Offline';
        return false;
    }
}

function startHealthMonitoring() {
    setInterval(checkHealth, 30000); // Check every 30 seconds
}

// Form Handlers
async function handleWebAppRequest(e) {
    e.preventDefault();
    
    const formData = new FormData(e.target);
    const data = {
        app_description: formData.get('app_description'),
        frontend_framework: formData.get('frontend_framework'),
        backend_framework: formData.get('backend_framework'),
        database: formData.get('database'),
        features: Array.from(formData.getAll('features')),
        project_name: formData.get('project_name')
    };

    await submitWebAppRequest(data);
}

async function handleCustomRequest(e) {
    e.preventDefault();
    
    const formData = new FormData(e.target);
    const data = {
        user_request: formData.get('user_request'),
        provider: formData.get('provider'),
        model: formData.get('model'),
        project_type: 'web_app'
    };

    await submitCustomRequest(data);
}

async function submitWebAppRequest(data) {
    if (!await checkHealth()) {
        showToast('API is not available. Please check the server.', 'error');
        return;
    }

    showLoadingModal('Generating your web application...');

    try {
        const response = await fetch('/generate-webapp', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const result = await response.json();
        showToast('Application generation started successfully!', 'success');
        
        // Start polling for job status
        startJobPolling(result.job_id);
        
    } catch (error) {
        console.error('Error submitting request:', error);
        showToast('Failed to start application generation.', 'error');
        hideLoadingModal();
    }
}

async function submitCustomRequest(data) {
    if (!await checkHealth()) {
        showToast('API is not available. Please check the server.', 'error');
        return;
    }

    showLoadingModal('Processing your custom request...');

    try {
        const response = await fetch('/run', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const result = await response.json();
        showToast('Custom request submitted successfully!', 'success');
        
        // Start polling for job status
        startJobPolling(result.job_id);
        
    } catch (error) {
        console.error('Error submitting request:', error);
        showToast('Failed to submit custom request.', 'error');
        hideLoadingModal();
    }
}

// Job Polling and Monitoring
function startJobPolling(jobId) {
    if (pollingInterval) {
        clearInterval(pollingInterval);
    }

    let progress = 0;
    const progressIncrement = 100 / 30; // Estimate 30 updates
    
    pollingInterval = setInterval(async () => {
        try {
            const status = await getJobStatus(jobId);
            
            if (status.status === 'completed') {
                clearInterval(pollingInterval);
                updateProgress(100);
                showToast('Application generation completed!', 'success');
                hideLoadingModal();
                
                // Refresh projects and jobs lists
                loadProjects();
                loadJobsStatus();
                updateStats();
                
            } else if (status.status === 'error') {
                clearInterval(pollingInterval);
                updateProgress(100);
                showToast(`Generation failed: ${status.error}`, 'error');
                hideLoadingModal();
                
            } else if (status.status === 'running') {
                progress = Math.min(progress + progressIncrement, 90);
                updateProgress(progress);
                
            } else if (status.status === 'queued') {
                progress = Math.min(progress + (progressIncrement / 2), 30);
                updateProgress(progress);
            }
            
        } catch (error) {
            console.error('Error polling job status:', error);
            clearInterval(pollingInterval);
            hideLoadingModal();
            showToast('Error monitoring job progress.', 'error');
        }
    }, 2000);
}

async function getJobStatus(jobId) {
    const response = await fetch(`/status/${jobId}`);
    if (!response.ok) {
        throw new Error('Failed to get job status');
    }
    return await response.json();
}

function updateProgress(percentage) {
    const progressFill = document.getElementById('progress-fill');
    const progressText = document.getElementById('progress-text');
    
    progressFill.style.width = `${percentage}%`;
    progressText.textContent = `${Math.round(percentage)}%`;
}

// Projects Management
async function loadProjects() {
    try {
        const response = await fetch('/projects');
        const data = await response.json();
        currentProjects = data.projects || [];
        displayProjects(currentProjects);
    } catch (error) {
        console.error('Error loading projects:', error);
        showToast('Failed to load projects.', 'error');
    }
}

function displayProjects(projects) {
    const container = document.getElementById('projects-list');
    
    if (projects.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-folder-open"></i>
                <h3>No projects yet</h3>
                <p>Create your first web application to get started!</p>
            </div>
        `;
        return;
    }

    container.innerHTML = projects.map(project => `
        <div class="project-card" data-project-id="${project.id}">
            <div class="project-info">
                <h3>${project.project_name || 'Unnamed Project'}</h3>
                <p>${project.description}</p>
                <div class="project-meta">
                    <span>Created: ${new Date(project.created_at * 1000).toLocaleString()}</span>
                    <span class="status-badge status-${project.status}">${project.status}</span>
                </div>
            </div>
            <div class="project-actions">
                ${project.status === 'completed' ? `
                    <button class="btn btn-primary" onclick="downloadProject('${project.id}')">
                        <i class="fas fa-download"></i> Download
                    </button>
                    <button class="btn btn-secondary" onclick="viewProjectFiles('${project.id}')">
                        <i class="fas fa-file-code"></i> Files
                    </button>
                ` : ''}
                <button class="btn btn-secondary" onclick="viewJobDetails('${project.id}')">
                    <i class="fas fa-info-circle"></i> Details
                </button>
            </div>
        </div>
    `).join('');
}

function filterProjects() {
    const searchTerm = document.getElementById('project-search').value.toLowerCase();
    const filtered = currentProjects.filter(project => 
        project.project_name?.toLowerCase().includes(searchTerm) ||
        project.description?.toLowerCase().includes(searchTerm)
    );
    displayProjects(filtered);
}

async function loadRecentProjects() {
    try {
        const response = await fetch('/projects');
        const data = await response.json();
        const recentProjects = (data.projects || []).slice(0, 5);
        
        const container = document.getElementById('recent-projects-list');
        if (recentProjects.length === 0) {
            container.innerHTML = '<p class="empty-state">No projects yet</p>';
            return;
        }
        
        container.innerHTML = recentProjects.map(project => `
            <div class="project-card">
                <div class="project-info">
                    <h4>${project.project_name || 'Unnamed Project'}</h4>
                    <p>${project.description}</p>
                    <div class="project-meta">
                        <span class="status-badge status-${project.status}">${project.status}</span>
                    </div>
                </div>
            </div>
        `).join('');
    } catch (error) {
        console.error('Error loading recent projects:', error);
    }
}

// Jobs Management
async function loadJobsStatus() {
    try {
        // For now, we'll use the projects endpoint since jobs are stored together
        const response = await fetch('/projects');
        const data = await response.json();
        currentJobs = data.projects || [];
        displayJobs(currentJobs);
    } catch (error) {
        console.error('Error loading jobs:', error);
        showToast('Failed to load jobs.', 'error');
    }
}

function displayJobs(jobs) {
    const container = document.getElementById('jobs-list');
    
    if (jobs.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-tasks"></i>
                <h3>No jobs yet</h3>
                <p>Submit a request to see job status here.</p>
            </div>
        `;
        return;
    }

    container.innerHTML = jobs.map(job => `
        <div class="job-card" data-job-id="${job.id}">
            <div class="job-info">
                <h3>${job.project_name || 'Unnamed Job'}</h3>
                <p>${job.description}</p>
                <div class="job-meta">
                    <span>Created: ${new Date(job.created_at * 1000).toLocaleString()}</span>
                    <span class="status-badge status-${job.status}">${job.status}</span>
                </div>
            </div>
            <div class="job-actions">
                <button class="btn btn-secondary" onclick="viewJobDetails('${job.id}')">
                    <i class="fas fa-info-circle"></i> Details
                </button>
                ${job.status === 'completed' ? `
                    <button class="btn btn-primary" onclick="downloadProject('${job.id}')">
                        <i class="fas fa-download"></i> Download
                    </button>
                ` : ''}
            </div>
        </div>
    `).join('');
}

function filterJobs() {
    const filter = document.getElementById('status-filter').value;
    let filtered = currentJobs;
    
    if (filter !== 'all') {
        filtered = currentJobs.filter(job => job.status === filter);
    }
    
    displayJobs(filtered);
}

// Project Actions
async function downloadProject(jobId) {
    try {
        const response = await fetch('/download-project', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ job_id: jobId })
        });

        if (!response.ok) {
            throw new Error('Download failed');
        }

        // Create download link
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        
        // Get filename from response headers or use job ID
        const contentDisposition = response.headers.get('content-disposition');
        let filename = `project_${jobId}.zip`;
        if (contentDisposition) {
            const filenameMatch = contentDisposition.match(/filename="(.+)"/);
            if (filenameMatch) {
                filename = filenameMatch[1];
            }
        }
        
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
        
        showToast('Project download started!', 'success');
    } catch (error) {
        console.error('Error downloading project:', error);
        showToast('Failed to download project.', 'error');
    }
}

async function viewProjectFiles(jobId) {
    try {
        const response = await fetch(`/project-files/${jobId}`);
        const data = await response.json();
        
        const modal = document.getElementById('project-files-modal');
        const title = document.getElementById('project-files-title');
        const content = document.getElementById('project-files-content');
        
        title.textContent = `Project Files - ${jobId}`;
        
        if (data.files && data.files.length > 0) {
            content.innerHTML = `
                <div class="file-tree">
                    <h4>Generated Files (${data.files.length} total)</h4>
                    ${data.files.map(file => `
                        <div class="file-item ${file.path.includes('/') ? 'folder' : 'file'}">
                            <i class="fas ${file.path.includes('/') ? 'fa-folder' : 'fa-file'}"></i>
                            <span>${file.path}</span>
                            <span class="file-size">(${formatFileSize(file.size)})</span>
                        </div>
                    `).join('')}
                </div>
            `;
        } else {
            content.innerHTML = '<p>No files found for this project.</p>';
        }
        
        showModal('project-files-modal');
    } catch (error) {
        console.error('Error loading project files:', error);
        showToast('Failed to load project files.', 'error');
    }
}

async function viewJobDetails(jobId) {
    try {
        const response = await fetch(`/result/${jobId}`);
        const data = await response.json();
        
        const modal = document.getElementById('job-details-modal');
        const title = document.getElementById('job-details-title');
        const content = document.getElementById('job-details-content');
        
        title.textContent = `Job Details - ${jobId}`;
        
        let detailsHtml = `
            <div class="job-details">
                <h4>Status: <span class="status-badge status-${data.status}">${data.status}</span></h4>
        `;
        
        if (data.project_summary) {
            detailsHtml += `
                <h4>Project Summary</h4>
                <p><strong>Total Files:</strong> ${data.project_summary.total_files || 0}</p>
                <p><strong>File Types:</strong> ${Object.entries(data.project_summary.file_types || {}).map(([ext, count]) => `${ext}: ${count}`).join(', ')}</p>
                
                <h4>Directory Structure</h4>
                <div class="file-tree">
                    ${(data.project_summary.directory_structure || []).map(item => `
                        <div class="file-item">${item}</div>
                    `).join('')}
                </div>
            `;
        }
        
        if (data.result) {
            detailsHtml += `
                <h4>Generation Result</h4>
                <pre class="result-output">${escapeHtml(data.result)}</pre>
            `;
        }
        
        if (data.error) {
            detailsHtml += `
                <h4>Error Details</h4>
                <pre class="error-output">${escapeHtml(data.error)}</pre>
            `;
        }
        
        detailsHtml += '</div>';
        content.innerHTML = detailsHtml;
        
        showModal('job-details-modal');
    } catch (error) {
        console.error('Error loading job details:', error);
        showToast('Failed to load job details.', 'error');
    }
}

// Stats and Dashboard
async function updateStats() {
    try {
        const response = await fetch('/projects');
        const data = await response.json();
        const projects = data.projects || [];
        
        const totalProjects = projects.length;
        const runningJobs = projects.filter(p => p.status === 'running').length;
        const completedJobs = projects.filter(p => p.status === 'completed').length;
        
        document.getElementById('total-projects').textContent = totalProjects;
        document.getElementById('running-jobs').textContent = runningJobs;
        document.getElementById('completed-jobs').textContent = completedJobs;
        
    } catch (error) {
        console.error('Error updating stats:', error);
    }
}

// Modal Management
function showModal(modalId) {
    document.getElementById(modalId).classList.add('active');
}

function closeModal(modalId) {
    document.getElementById(modalId).classList.remove('active');
}

function showLoadingModal(message) {
    document.getElementById('loading-message').textContent = message;
    document.getElementById('progress-fill').style.width = '0%';
    document.getElementById('progress-text').textContent = '0%';
    showModal('loading-modal');
}

function hideLoadingModal() {
    closeModal('loading-modal');
}

// Toast Notifications
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <i class="fas ${getToastIcon(type)}"></i>
        <span>${message}</span>
    `;
    
    container.appendChild(toast);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (toast.parentNode) {
            toast.parentNode.removeChild(toast);
        }
    }, 5000);
}

function getToastIcon(type) {
    switch(type) {
        case 'success': return 'fa-check-circle';
        case 'error': return 'fa-exclamation-circle';
        case 'warning': return 'fa-exclamation-triangle';
        default: return 'fa-info-circle';
    }
}

// Utility Functions
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function escapeHtml(unsafe) {
    return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// Close modals when clicking outside
document.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal')) {
        e.target.classList.remove('active');
    }
});

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        document.querySelectorAll('.modal.active').forEach(modal => {
            modal.classList.remove('active');
        });
    }
});