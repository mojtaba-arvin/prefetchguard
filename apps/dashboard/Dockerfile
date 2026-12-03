FROM node:22-alpine

ENV NODE_ENV=production
WORKDIR /app
COPY --chown=node:node index.html styles.css app.mjs api.mjs metrics.mjs server.mjs ./
USER node
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 CMD node -e "fetch('http://127.0.0.1:8080/healthz').then(r => { if (!r.ok) process.exit(1); }).catch(() => process.exit(1))"
CMD ["node", "server.mjs"]
