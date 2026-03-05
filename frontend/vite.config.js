import { defineConfig } from 'vite';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
    root: __dirname,
    publicDir: path.join(__dirname, '..', 'output'),
    server: {
        port: 5173,
        proxy: {
            '/analyze': {
                target: 'http://localhost:8000',
                changeOrigin: true,
            },
            '/status': {
                target: 'http://localhost:8000',
                changeOrigin: true,
            },
            '/summary': {
                target: 'http://localhost:8000',
                changeOrigin: true,
                rewrite: (path) => path.replace('/summary', '/summary'),
            },
        },
        fs: {
            allow: [
                __dirname,
                path.join(__dirname, '..', 'output'),
            ],
        },
    },
    build: {
        outDir: 'dist',
    },
});
