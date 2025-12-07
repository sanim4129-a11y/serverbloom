import { mainComponent } from './components/main.js';

document.addEventListener('DOMContentLoaded', () => {
    const appRoot = document.getElementById('app');
    if (appRoot) {
        appRoot.appendChild(mainComponent());
    } else {
        console.error('App root element not found!');
    }
});
