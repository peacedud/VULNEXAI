FROM node:24-bookworm-slim
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY apps/web/package*.json ./
COPY apps/web/scripts scripts
RUN npm ci
COPY apps/web .
RUN npm run build && chmod -R a+rX /app
USER node
EXPOSE 3000
CMD ["npm","run","start"]
