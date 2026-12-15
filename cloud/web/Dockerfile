FROM node:22-alpine
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json .
RUN npm install
COPY . .
RUN node --experimental-strip-types --test story.test.mjs
RUN npm run build && npm run check && chown -R node:node .next
USER node
CMD ["npm","start"]
