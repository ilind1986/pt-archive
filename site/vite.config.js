import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

// base './' so the build works from any sub-path (GitHub Pages, Cloudflare Pages, a folder)
export default defineConfig({ base: './', plugins: [svelte()] });
