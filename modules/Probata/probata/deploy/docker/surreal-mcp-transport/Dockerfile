FROM golang:1.26.6-bookworm AS build
WORKDIR /src
COPY modules/Probata/probata/deploy/docker/surreal-mcp-transport/go.mod modules/Probata/probata/deploy/docker/surreal-mcp-transport/go.sum ./
RUN go mod download
COPY modules/Probata/probata/deploy/docker/surreal-mcp-transport/*.go ./
RUN test -z "$(gofmt -l *.go)" \
 && CGO_ENABLED=0 go build -trimpath -o /out/surreal-mcp-transport .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/surreal-mcp-transport /surreal-mcp-transport
EXPOSE 8080
ENTRYPOINT ["/surreal-mcp-transport"]
