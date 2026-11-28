FROM golang:1.26.6-bookworm AS build
WORKDIR /src
COPY modules/Probata/probata/deploy/docker/surreal-mcp-transport/main.go ./main.go
RUN test -z "$(gofmt -l main.go)" \
 && CGO_ENABLED=0 go build -trimpath -o /out/surreal-mcp-transport main.go

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/surreal-mcp-transport /surreal-mcp-transport
EXPOSE 8080
ENTRYPOINT ["/surreal-mcp-transport"]
