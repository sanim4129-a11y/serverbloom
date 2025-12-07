// Auth0 configuration
const auth0Config = {
    domain: 'dev-hof35z845ungr3c1.us.auth0.com',
    clientId: 'aCvqtayyeZ38Bepv9VvhRbdbBECFjKXX',
    audience: 'https://sharepilot.ng',
    redirectUri: window.location.origin
};

// Token storage keys
const TOKEN_KEY = 'auth0_token';
const USER_KEY = 'auth0_user';

// Initialize when page loads
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
    
    // Add event listeners
    document.getElementById('login-btn').addEventListener('click', login);
    document.getElementById('logout-btn').addEventListener('click', logout);
});

// Initialize the application
async function initializeApp() {
    try {
        // Check for redirect callback
        const query = window.location.search;
        if (query.includes('code=') && query.includes('state=')) {
            await handleRedirectCallback();
            return;
        }

        // Check if user is already logged in
        const token = getStoredToken();
        const user = getStoredUser();
        
        if (token && user) {
            // Verify token is still valid
            if (!isTokenExpired(token)) {
                await showDashboard();
            } else {
                // Try to refresh token
                try {
                    await refreshToken();
                } catch (error) {
                    console.log('Token refresh failed, requiring new login');
                    clearStoredAuth();
                    showLogin();
                }
            }
        } else {
            showLogin();
        }
    } catch (error) {
        console.error('Initialization failed:', error);
        showLogin();
    }
}

// Show login section
function showLogin() {
    document.getElementById('login-section').classList.remove('hidden');
    document.getElementById('dashboard-section').classList.add('hidden');
}

// Show dashboard section
async function showDashboard() {
    try {
        showLoading(true);
        
        const user = getStoredUser();
        const token = getStoredToken();
        
        if (!user || !token) {
            throw new Error('No user or token found');
        }
        
        // Update UI with user info
        document.getElementById('user-name').textContent = user.name || 'User';
        document.getElementById('user-email').textContent = user.email;
        document.getElementById('user-picture').src = user.picture || '';
        
        // Display roles from token
        const tokenPayload = JSON.parse(atob(token.split('.')[1]));
        const roles = tokenPayload['https://sharepilot.ng/roles'] || [];
        document.getElementById('user-roles').textContent = 'Roles: ' + roles.join(', ');
        
        // Show dashboard
        document.getElementById('login-section').classList.add('hidden');
        document.getElementById('dashboard-section').classList.remove('hidden');
        
    } catch (error) {
        console.error('Failed to show dashboard:', error);
        alert('Failed to load user information');
        showLogin();
    } finally {
        showLoading(false);
    }
}

// Login function - redirect to Auth0
function login() {
    const state = generateRandomString();
    const codeVerifier = generateRandomString();
    const codeChallenge = base64URLEncode(sha256(codeVerifier));
    
    // Store code verifier and state for callback
    sessionStorage.setItem('auth0_code_verifier', codeVerifier);
    sessionStorage.setItem('auth0_state', state);
    
    const authUrl = new URL(`https://${auth0Config.domain}/authorize`);
    const params = {
        client_id: auth0Config.clientId,
        redirect_uri: auth0Config.redirectUri,
        audience: auth0Config.audience,
        response_type: 'code',
        scope: 'openid profile email',
        state: state,
        code_challenge: codeChallenge,
        code_challenge_method: 'S256'
    };
    
    Object.keys(params).forEach(key => 
        authUrl.searchParams.append(key, params[key])
    );
    
    window.location.href = authUrl.toString();
}

// Handle redirect callback from Auth0
async function handleRedirectCallback() {
    try {
        showLoading(true);
        
        const urlParams = new URLSearchParams(window.location.search);
        const code = urlParams.get('code');
        const state = urlParams.get('state');
        const storedState = sessionStorage.getItem('auth0_state');
        
        if (!code) {
            throw new Error('No authorization code found');
        }
        
        if (state !== storedState) {
            throw new Error('Invalid state parameter');
        }
        
        // Exchange code for tokens
        const tokenData = await exchangeCodeForTokens(code);
        
        // Store tokens and user info
        storeToken(tokenData.access_token);
        storeUser(tokenData.id_token);
        
        // Clean up URL and session storage
        window.history.replaceState({}, document.title, '/');
        sessionStorage.removeItem('auth0_code_verifier');
        sessionStorage.removeItem('auth0_state');
        
        await showDashboard();
        
    } catch (error) {
        console.error('Callback handling failed:', error);
        alert('Authentication failed. Please try again.');
        showLogin();
    } finally {
        showLoading(false);
    }
}

// Exchange authorization code for tokens
async function exchangeCodeForTokens(code) {
    const codeVerifier = sessionStorage.getItem('auth0_code_verifier');
    
    if (!codeVerifier) {
        throw new Error('No code verifier found');
    }
    
    const response = await fetch(`https://${auth0Config.domain}/oauth/token`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            grant_type: 'authorization_code',
            client_id: auth0Config.clientId,
            code_verifier: codeVerifier,
            code: code,
            redirect_uri: auth0Config.redirectUri
        })
    });
    
    if (!response.ok) {
        throw new Error(`Token exchange failed: ${response.status}`);
    }
    
    return await response.json();
}

// Refresh access token
async function refreshToken() {
    // Note: This requires offline_access scope and refresh token
    // For simplicity, we'll redirect to login when token expires
    console.log('Token refresh not implemented - redirecting to login');
    clearStoredAuth();
    showLogin();
}

// Logout function
function logout() {
    clearStoredAuth();
    
    // Redirect to Auth0 logout
    const logoutUrl = new URL(`https://${auth0Config.domain}/v2/logout`);
    logoutUrl.searchParams.append('client_id', auth0Config.clientId);
    logoutUrl.searchParams.append('returnTo', auth0Config.redirectUri);
    
    window.location.href = logoutUrl.toString();
}

// Storage functions
function storeToken(token) {
    localStorage.setItem(TOKEN_KEY, token);
}

function getStoredToken() {
    return localStorage.getItem(TOKEN_KEY);
}

function storeUser(idToken) {
    const payload = JSON.parse(atob(idToken.split('.')[1]));
    const user = {
        name: payload.name,
        email: payload.email,
        picture: payload.picture,
        sub: payload.sub
    };
    localStorage.setItem(USER_KEY, JSON.stringify(user));
}

function getStoredUser() {
    const userStr = localStorage.getItem(USER_KEY);
    return userStr ? JSON.parse(userStr) : null;
}

function clearStoredAuth() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
}

// Utility functions
function isTokenExpired(token) {
    try {
        const payload = JSON.parse(atob(token.split('.')[1]));
        const exp = payload.exp * 1000; // Convert to milliseconds
        return Date.now() >= exp;
    } catch {
        return true;
    }
}

function generateRandomString() {
    const array = new Uint8Array(32);
    crypto.getRandomValues(array);
    return Array.from(array, byte => byte.toString(16).padStart(2, '0')).join('');
}

function base64URLEncode(buffer) {
    return btoa(String.fromCharCode(...new Uint8Array(buffer)))
        .replace(/\+/g, '-')
        .replace(/\//g, '_')
        .replace(/=/g, '');
}

async function sha256(str) {
    const encoder = new TextEncoder();
    const data = encoder.encode(str);
    const hash = await crypto.subtle.digest('SHA-256', data);
    return hash;
}

// Show/hide loading spinner
function showLoading(show) {
    document.getElementById('loading').classList.toggle('hidden', !show);
}

// API Call functions
async function callUserService() {
    await callApi('user-service', 'https://researchers.sharepilot.ng/api/users/me', 'user-result');
}

async function callFileService() {
    await callApi('file-service', '/api/files', 'file-result');
}

async function callBillingService() {
    await callApi('billing-service', '/api/billing/invoices', 'billing-result');
}

// Generic API call function
async function callApi(service, endpoint, resultElementId) {
    try {
        showLoading(true);
        const resultElement = document.getElementById(resultElementId);
        resultElement.innerHTML = 'Calling API...';
        resultElement.className = 'result';

        
        // Get access token
        const token = getStoredToken();
        
        if (!token) {
            throw new Error('No access token available');
        }
        
        // Make API call  fetch(`https://${service}.sharepilot.ng${endpoint}
        const response = await fetch(endpoint, {
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
           
        }
        
        const data = await response.json();
        resultElement.innerHTML = `<pre>${JSON.stringify(data, null, 2)}</pre>`;
        resultElement.classList.add('success');
        
    } catch (error) {
        console.error('API call failed:', error);
        const resultElement = document.getElementById(resultElementId);
        resultElement.innerHTML = `Error: ${error.message}`;
        resultElement.classList.add('error');
    } finally {
        showLoading(false);
    }
}