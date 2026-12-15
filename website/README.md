# PrefetchGuard website

This is the static marketing site for PrefetchGuard. It is built with Vite and TanStack Start and is deployed to GitHub Pages; it has no Netlify adapter, Netlify configuration, server runtime, or Netlify dependency.

## Local development

Requirements: Node.js 24 or newer.

```sh
npm install
npm run dev
```

## Build and verify

```sh
npm run typecheck
npm test
npm run build
npm run preview
```

The build statically prerenders the site into `dist/client`. The Vite base path is `/prefetchguard/`, matching the GitHub Pages project URL.

## GitHub Pages

The workflow at `.github/workflows/website-pages.yml` builds and tests the site on pull requests, then deploys it after changes reach `main`.

One-time repository setup: open **Settings → Pages → Build and deployment** and select **GitHub Actions** as the source. GitHub Pages is currently disabled for this repository, so the first deployment cannot complete until that repository setting is enabled.

Published URL: https://mojtaba-arvin.github.io/prefetchguard/
