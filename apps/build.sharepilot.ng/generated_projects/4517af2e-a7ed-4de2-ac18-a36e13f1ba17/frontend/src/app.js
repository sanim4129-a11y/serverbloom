import MainComponent from './components/main.js';

document.addEventListener('DOMContentLoaded', () => {
    const appRoot = document.getElementById('app');
    if (appRoot) {
        const mainComponent = new MainComponent(appRoot);
        mainComponent.render();
    } else {
        console.error('App root element not found!');
    }
});
