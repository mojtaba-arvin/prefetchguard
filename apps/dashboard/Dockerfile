FROM nginxinc/nginx-unprivileged:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html styles.css app.mjs api.mjs metrics.mjs /usr/share/nginx/html/

EXPOSE 8080
USER 101
