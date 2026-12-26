FROM nginxinc/nginx-unprivileged:1.31-alpine
# FROM nginxinc/nginx-unprivileged:1.31-alpine
RUN apk upgrade --no-cache

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html

EXPOSE 8080