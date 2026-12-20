FROM node:22-alpine AS ui-build
WORKDIR /src/ui
COPY ui/package.json ./
RUN npm install
COPY ui/ ./
RUN npm run build

FROM golang:1.24-alpine AS go-build
WORKDIR /src
COPY go.mod ./
COPY catalog/ ./catalog/
COPY specs/ ./specs/
COPY skills/ ./skills/
COPY *.go ./
COPY --from=ui-build /src/ui/dist ./ui/dist
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /melissa-mcp .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=go-build /melissa-mcp /melissa-mcp
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT ["/melissa-mcp"]
