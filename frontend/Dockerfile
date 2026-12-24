FROM node:22-alpine AS build
WORKDIR /app
RUN npm install -g pnpm@12.3.4
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
# Same argument as before in docker-compose.yml: where the browser finds the API.
ARG VITE_API_URL=http://localhost:8080
ENV NEXT_PUBLIC_CAVT_API=$VITE_API_URL NEXT_TELEMETRY_DISABLED=1
RUN pnpm build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/out /usr/share/nginx/html
EXPOSE 80
