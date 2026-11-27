import React from 'react';
import {createRoot} from 'react-dom/client';
import App from './App.jsx';
import './style.css';
// Apply the saved theme before React paints to prevent a light-mode flash.
try { document.documentElement.dataset.theme = localStorage.getItem('foodie_dark') === 'true' ? 'dark' : 'light'; } catch {}
createRoot(document.getElementById('root')).render(<App/>);
