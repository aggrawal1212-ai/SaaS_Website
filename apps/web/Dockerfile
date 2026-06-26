FROM mcr.microsoft.com/playwright:v1.51.1-noble

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 3000
CMD ["npm", "run", "dev", "--", "--turbo", "--hostname", "0.0.0.0"]
