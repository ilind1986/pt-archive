import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import feedback from './dev/feedback-plugin.js';

// One id per build, appended to every data URL. GitHub Pages caches every file for 10 minutes, so without it a
// visitor can pair a new bundle with the previous build's data (and a changed data format then fails to load).
const BUILD = (process.env.GITHUB_SHA ?? Date.now().toString(36)).slice(0, 10);

// base './' so the build works from any sub-path (GitHub Pages, Cloudflare Pages, a folder)
export default defineConfig({ base: './', plugins: [svelte(), feedback()], define: { __BUILD__: JSON.stringify(BUILD) } });
